// Diagnostic only: compare Kautham's actual attached Link transform with the
// can world pose. Build instructions and recorded output are in
// docs/ATTACHMENT_TRANSFORM_DIAGNOSTIC.md.
#include <kautham/kauthamshell.h>
#include <kautham/problem/link.h>
#include <Eigen/Geometry>
#include <iomanip>
#include <iostream>
#include <vector>
int main(int argc, char** argv) {
  if (argc != 3) return 2;
  Kautham::kauthamshell kth;
  if (!kth.openProblem(argv[1], {argv[2]})) { std::cerr << "open failed\n"; return 3; }
  if (!kth.setRobControlsNoQuery("controls/tiago_torso_arm_gripper_can1_west_source.cntr")) { std::cerr << "control failed\n"; return 4; }
  std::vector<double> pickup={.885714286,.5,.93,.62,.57,.825,.11,.55,1.0};
  auto show=[&](const char* name) {
    Eigen::AffineCompact3d can;
    kth.getObstaclePos("cokecan_1",can);
    auto obs=kth.getObstaclesMap().at("cokecan_1");
    auto link=obs->getLinkAttachedTo();
    Eigen::AffineCompact3d gripper=link->getTransformationEigen();
    Eigen::Affine3d rel=gripper.inverse()*can;
    std::cout<<name<<" gripper="<<gripper.translation().transpose()<<" gripper_q="<<Eigen::Quaterniond(gripper.rotation()).coeffs().transpose()<<" can="<<can.translation().transpose()<<" local="<<rel.translation().transpose()<<" q="<<Eigen::Quaterniond(rel.rotation()).coeffs().transpose()<<std::endl;
  };
  if (!kth.setRobotsConfig(pickup)) { std::cerr<<"pickup failed\n"; return 5; }
  if (!kth.attachObstacle2RobotLink("tiago","gripper_link","cokecan_1")) { std::cerr<<"attach failed\n"; return 6; }
  show("attached");
  pickup[0]=.9;
  if (!kth.setRobotsConfig(pickup)) return 7;
  show("lift");
  std::vector<double> home={.2,.02,.59,.69,.75,.15,.96,.5,1.0};
  if (!kth.setRobotsConfig(home)) return 8;
  show("retreat");
  return 0;
}
