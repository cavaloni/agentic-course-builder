class MetricsRecorder:
    def record(self, name: str, value: float, tags: dict | None = None):
        raise NotImplementedError("Metrics recorder not implemented yet.")
