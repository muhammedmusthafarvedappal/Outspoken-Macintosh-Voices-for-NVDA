class IndexCommand(object):
    def __init__(self, index):
        self.index = index

    def __repr__(self):
        return "IndexCommand(%r)" % self.index


class CharacterModeCommand(object):
    def __init__(self, state):
        self.state = state
