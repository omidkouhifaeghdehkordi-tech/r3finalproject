"""Show what Tiago says as text above it in RViz, the places that are dirty, and a box in the way."""

import textwrap
import xml.etree.ElementTree as ET

TOPIC = "/tiago_says"  # the display "Tiago says" in the RViz configuration
ROBOT_FRAME = "kthm_robot0_base_footprint"
WORLD_FRAME = "kthm_world"


def rviz_text(sentence, width=44):
    """Short lines. RViz draws spaces far too wide, and tabs only a little."""
    lines = textwrap.wrap(sentence, width, break_on_hyphens=False)
    return "\n".join(line.replace(" ", "\t") for line in lines)


class SpeechBubble:
    def __init__(self, node):
        from visualization_msgs.msg import Marker
        self.marker = Marker
        self.publisher = node.create_publisher(Marker, TOPIC, 1)

    def show(self, sentence, seconds=15):
        bubble = self.marker(type=self.marker.TEXT_VIEW_FACING, text=rviz_text(sentence),
                             frame_locked=True)  # stays above Tiago when it drives
        bubble.header.frame_id = ROBOT_FRAME
        bubble.pose.position.z = 1.75
        bubble.pose.orientation.w = 1.0
        bubble.scale.z = .11
        bubble.color.r = bubble.color.g = bubble.color.b = bubble.color.a = 1.0
        bubble.lifetime.sec = seconds
        self.publisher.publish(bubble)


class FloorBox:
    """The box in the way. Kautham shows RViz only the objects that a scene had at the start."""

    def __init__(self, node, model):
        from visualization_msgs.msg import Marker
        self.marker, self.model = Marker, model
        self.publisher = node.create_publisher(Marker, TOPIC, 10)

    def show(self, x, y):
        box = self.marker(type=self.marker.CUBE, ns="box")
        box.header.frame_id = WORLD_FRAME
        box.scale.x, box.scale.y, box.scale.z = map(float, ET.parse(self.model).find(".//visual//box").get("size").split())
        box.pose.position.x, box.pose.position.y, box.pose.position.z = x, y, box.scale.z / 2
        box.pose.orientation.w = 1.0
        box.color.r, box.color.g, box.color.b, box.color.a = .72, .53, .32, 1.0
        self.publisher.publish(box)


class DirtySpots:
    """Brown spots on the counter. They are only a picture: Kautham does not know them."""

    def __init__(self, node):
        from visualization_msgs.msg import Marker
        self.marker = Marker
        self.publisher = node.create_publisher(Marker, TOPIC, 10)

    def _publish(self, position, name, action):
        spot = self.marker(type=self.marker.CYLINDER, action=action, ns=f"dirty_{name}")
        spot.header.frame_id = WORLD_FRAME
        spot.pose.position.x, spot.pose.position.y, spot.pose.position.z = position[0] - .03, position[1], .9035
        spot.pose.orientation.w = 1.0
        spot.scale.x, spot.scale.y, spot.scale.z = .16, .20, .001
        spot.color.r, spot.color.g, spot.color.b, spot.color.a = .45, .25, .08, 1.0
        self.publisher.publish(spot)

    def show(self, position, name):
        self._publish(position, name, self.marker.ADD)

    def remove(self, position, name):
        self._publish(position, name, self.marker.DELETE)
