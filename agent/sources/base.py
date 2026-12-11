class Source:
    name = "base"

    def fetch(self) -> list[dict]:
        raise NotImplementedError

    def enrich(self, candidate: dict) -> dict:
        return candidate
