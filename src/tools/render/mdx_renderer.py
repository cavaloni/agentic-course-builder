from src.tools.interfaces import RenderOutput, Renderer


class MdxRenderer(Renderer):
    def render_lesson(self, lesson, template: str) -> RenderOutput:
        content = f"# {lesson.title}\n\n{lesson.sections[0].content_markdown}"
        return RenderOutput(
            suggested_path=f"lessons/{lesson.slug}.mdx",
            content=content,
            format="mdx",
        )

    def render_course_manifest(self, course: dict) -> RenderOutput:
        return RenderOutput(
            suggested_path="course_manifest.json",
            content=str(course.get("manifest", {})),
            format="json",
        )

    def render_site(self, course: dict, output_dir: str) -> list[RenderOutput]:
        return [self.render_course_manifest(course)]
