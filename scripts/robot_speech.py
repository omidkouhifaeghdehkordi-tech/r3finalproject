"""Show what Tiago says as text above it in RViz."""

import textwrap

TOPIC = "/tiago_says"  # the display "Tiago says" in the RViz configuration
ROBOT_FRAME = "kthm_robot0_base_footprint"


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
