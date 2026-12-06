# Minimal offline stand-in for rospy (replication only): the GelSlim scripts only use
# Subscriber/init_node/spin/is_shutdown; frames are injected by gelslim_offline.py instead.
class Subscriber(object):
    def __init__(self, *a, **k):
        self.args = a
def init_node(*a, **k):
    pass
def is_shutdown():
    return True
def spin():
    pass
