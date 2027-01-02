#include <behaviortree_cpp/bt_factory.h>
#include <behaviortree_cpp/loggers/bt_cout_logger.h>

#include <sys/socket.h>
#include <sys/un.h>
#include <unistd.h>

#include <chrono>
#include <cstring>
#include <future>
#include <iostream>
#include <memory>
#include <stdexcept>
#include <string>

namespace {
std::string ask_server(const std::string& socket_path, const std::string& request) {
  int fd = ::socket(AF_UNIX, SOCK_STREAM, 0);
  if (fd < 0) throw std::runtime_error("cannot create BT stage socket");
  struct Guard { int fd; ~Guard() { ::close(fd); } } guard{fd};
  sockaddr_un address{};
  address.sun_family = AF_UNIX;
  if (socket_path.size() >= sizeof(address.sun_path))
    throw std::runtime_error("BT stage socket path too long");
  std::strncpy(address.sun_path, socket_path.c_str(), sizeof(address.sun_path) - 1);
  if (::connect(fd, reinterpret_cast<sockaddr*>(&address), sizeof(address)) != 0)
    throw std::runtime_error("cannot connect to BT stage server");
  std::string outgoing = request + "\n";
  size_t sent = 0;
  while (sent < outgoing.size()) {
    auto count = ::write(fd, outgoing.data() + sent, outgoing.size() - sent);
    if (count <= 0) throw std::runtime_error("cannot send BT stage request");
    sent += static_cast<size_t>(count);
  }
  std::string reply;
  char character;
  while (reply.size() < 4096 && ::read(fd, &character, 1) == 1 && character != '\n')
    reply += character;
  return reply;
}

// Read a port as text and keep it safe for the tab-separated request.
std::string port_text(const BT::TreeNode& node, const char* key) {
  auto value = node.getInput<std::string>(key);
  std::string text = value ? value.value() : std::string{};
  if (text.find_first_of("\t\r\n") != std::string::npos)
    throw std::runtime_error(std::string("invalid BT port value: ") + key);
  return text;
}

// Runs one stage on the server. The planner ports are used by PlanMotion only.
class StageAction : public BT::StatefulActionNode {
public:
  StageAction(const std::string& name, const BT::NodeConfig& config,
              std::string stage, std::string socket_path)
      : BT::StatefulActionNode(name, config), stage_(std::move(stage)), socket_(std::move(socket_path)) {}

  static BT::PortsList providedPorts() {
    return {BT::InputPort<std::string>("robot", "tiago", "PDDL robot ID"),
            BT::InputPort<std::string>("object_id", "", "PDDL object ID"),
            BT::InputPort<std::string>("source", "", "PDDL source location"),
            BT::InputPort<std::string>("destination", "", "PDDL destination location"),
            BT::InputPort<std::string>("motion", "", "motion to plan"),
            BT::InputPort<std::string>("planner", "", "Kautham planner name"),
            BT::InputPort<std::string>("range", "", "planner Range parameter"),
            BT::InputPort<std::string>("max_time", "", "planning time limit in seconds")};
  }

  BT::NodeStatus onStart() override {
    std::string request = stage_;
    for (const char* key : {"robot", "object_id", "source", "destination",
                            "motion", "planner", "range", "max_time"})
      request += "\t" + port_text(*this, key);
    future_ = std::async(std::launch::async, [socket = socket_, stage = stage_, request] {
      std::string reply = ask_server(socket, request);
      bool passed = reply.rfind("PASS\t", 0) == 0;
      (passed ? std::cout : std::cerr) << "stage " << stage << ": " << reply << std::endl;
      return passed;
    });
    return BT::NodeStatus::RUNNING;
  }

  BT::NodeStatus onRunning() override {
    if (future_.wait_for(std::chrono::milliseconds(0)) != std::future_status::ready)
      return BT::NodeStatus::RUNNING;
    try {
      return future_.get() ? BT::NodeStatus::SUCCESS : BT::NodeStatus::FAILURE;
    } catch (const std::exception& error) {
      std::cerr << stage_ << ": " << error.what() << std::endl;
      return BT::NodeStatus::FAILURE;
    }
  }

  void onHalted() override {
    // A Kautham operation cannot be cancelled safely. Wait for its result.
    if (future_.valid()) future_.wait();
  }

private:
  std::string stage_, socket_;
  std::future<bool> future_;
};

// Asks the server a yes/no question about the measured state. A server error
// stops the tree, because an unknown state must not be read as "false".
class StageCondition : public BT::ConditionNode {
public:
  StageCondition(const std::string& name, const BT::NodeConfig& config,
                 std::string condition, std::string socket_path)
      : BT::ConditionNode(name, config), condition_(std::move(condition)),
        socket_(std::move(socket_path)) {}

  static BT::PortsList providedPorts() {
    return {BT::InputPort<std::string>("robot", "tiago", "PDDL robot ID"),
            BT::InputPort<std::string>("object_id", "", "PDDL object ID"),
            BT::InputPort<std::string>("location", "", "PDDL location")};
  }

  BT::NodeStatus tick() override {
    std::string request = "CONDITION\t" + condition_;
    for (const char* key : {"robot", "object_id", "location"})
      request += "\t" + port_text(*this, key);
    std::string reply = ask_server(socket_, request);
    // After the answer the server may add what Tiago says about it.
    const std::string answer = reply.substr(0, reply.find('\t'));
    if (answer != reply) std::cout << "condition " << condition_ << ": " << reply << std::endl;
    if (answer == "TRUE") return BT::NodeStatus::SUCCESS;
    if (answer == "FALSE") return BT::NodeStatus::FAILURE;
    throw std::runtime_error("condition " + condition_ + ": " + reply);
  }

private:
  std::string condition_, socket_;
};

// Runs the tree of a plan that was made during the run. The server says which file it is.
// The old tree stays alive around it, and Kautham and the server keep their state. The new
// tree can have such a node as well, so every further surprise leads to one more tree inside.
class RunNewPlan : public BT::StatefulActionNode {
public:
  RunNewPlan(const std::string& name, const BT::NodeConfig& config,
             BT::BehaviorTreeFactory* factory, std::string socket_path)
      : BT::StatefulActionNode(name, config), factory_(factory), socket_(std::move(socket_path)) {}

  static BT::PortsList providedPorts() { return {}; }

  BT::NodeStatus onStart() override {
    const std::string reply = ask_server(socket_, "NEW_TREE");
    const size_t file = reply.find('\t'), id = reply.rfind('\t');
    if (reply.rfind("PASS\t", 0) != 0 || id == file) {
      std::cerr << "RunNewPlan: " << reply << std::endl;
      return BT::NodeStatus::FAILURE;
    }
    factory_->registerBehaviorTreeFromFile(reply.substr(file + 1, id - file - 1));
    logger_.reset();
    tree_ = std::make_unique<BT::Tree>(factory_->createTree(reply.substr(id + 1)));
    logger_ = std::make_unique<BT::StdCoutLogger>(*tree_);
    std::cout << "NEW TREE: " << reply.substr(id + 1) << std::endl;
    return tree_->tickOnce();
  }

  BT::NodeStatus onRunning() override { return tree_->tickOnce(); }

  void onHalted() override {
    if (tree_) tree_->haltTree();
  }

private:
  BT::BehaviorTreeFactory* factory_;
  std::string socket_;
  std::unique_ptr<BT::Tree> tree_;
  std::unique_ptr<BT::StdCoutLogger> logger_;  // destroyed before the tree it watches
};
}  // namespace

int main(int argc, char** argv) {
  if (argc < 3 || argc > 4) {
    std::cerr << "usage: rob3_bt_problem1 TREE_XML STAGE_SOCKET [TREE_ID]\n";
    return 2;
  }
  try {
    BT::BehaviorTreeFactory factory;
    const std::string socket = argv[2];
    for (const std::string id : {"InitializeScenario", "ClassifyForSorting", "PlanMotion",
                                 "GraspObject", "RetreatWithObject", "TransportObject",
                                 "EmptyGlass", "RecycleCan", "StoreGlass", "ClearPlacement",
                                 "ReturnEmpty", "VerifyGoal", "PlanAgain",
                                 "WipePlace", "PutBackSponge", "LookIntoGlass", "LookAtPlace",
                                 "StepBack", "GiveUpObject", "GraspHandle", "MoveHandle",
                                 "LeaveHandle", "LoadDishwasher", "ServeDrink"})
      factory.registerNodeType<StageAction>(id, id, socket);
    for (const std::string id : {"IsHolding", "HandEmpty", "RobotAt", "IsAssigned", "IsSorted",
                                 "ContainsLiquid", "IsEmpty", "CanReach", "FoundSurprise",
                                 "IsClean", "PlaceIsEmpty", "ToolAt", "WasSeen", "IsOpen",
                                 "IsClosed", "HoldsHandle"})
      factory.registerNodeType<StageCondition>(id, id, socket);
    factory.registerNodeType<RunNewPlan>("RunNewPlan", &factory, socket);
    factory.registerBehaviorTreeFromFile(argv[1]);
    BT::Tree tree = factory.createTree(argc == 4 ? argv[3] : "KitchenSortingProblem1");
    BT::StdCoutLogger logger(tree);
    auto status = tree.tickWhileRunning(std::chrono::milliseconds(50));
    std::cout << "BT RESULT: " << BT::toStr(status) << std::endl;
    return status == BT::NodeStatus::SUCCESS ? 0 : 1;
  } catch (const std::exception& error) {
    std::cerr << "BT ERROR: " << error.what() << std::endl;
    return 2;
  }
}
