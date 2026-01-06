from src.tools.interfaces import Renderer, RenderOutput


class SiteGenerator(Renderer):
    def render_lesson(self, lesson, template: str) -> RenderOutput:
        raise NotImplementedError("Site generator is not implemented yet.")

    def render_course_manifest(self, course: dict) -> RenderOutput:
        raise NotImplementedError("Site generator is not implemented yet.")

    def render_site(self, course: dict, output_dir: str) -> list[RenderOutput]:
        raise NotImplementedError("Site generator is not implemented yet.")
