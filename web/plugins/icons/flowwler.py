"""Show the flowwler icon on every flowwler service, without a rule."""

from cmk.gui.views.icon import Icon, icon_and_action_registry


@icon_and_action_registry.register
class FlowwlerIcon(Icon):
    @classmethod
    def ident(cls):
        return "flowwler"

    @classmethod
    def title(cls):
        return "flowwler"

    def columns(self):
        return ["check_command"]

    def default_toplevel(self):
        return True

    def render(self, what, row, tags, custom_vars):
        if what == "service" and row["service_check_command"].startswith("check_mk-flowwler_"):
            return "flowwler", "flowwler", None
        return None
