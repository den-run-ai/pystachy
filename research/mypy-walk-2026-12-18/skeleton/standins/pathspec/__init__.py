# probe stand-in: throwing stub, not an implementation
class GitIgnoreSpec:
    @staticmethod
    def from_lines(kind: str, lines: list[str]) -> "GitIgnoreSpec":
        raise NotImplementedError("pathspec")

    def match_file(self, path: str) -> bool:
        raise NotImplementedError("pathspec")
