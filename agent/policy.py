from .actions import ActionDenied


class Policy:
    def __init__(self, require_confirmation=False, confirm_callback=None):
        self.require_confirmation = require_confirmation
        self.confirm_callback = confirm_callback

    def check(self, action):
        if not self.require_confirmation:
            return
        callback = self.confirm_callback or (lambda a: True)
        if not callback(action):
            raise ActionDenied(f"action refusée: {action}")
