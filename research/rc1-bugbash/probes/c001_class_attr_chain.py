class Job:
    retries = backoff = 0
    owner = None
    label = "job"
    label += "-v2"
    def claim(self, who: str) -> None:
        self.owner = who

j = Job()
print(j.owner, Job.label, j.retries, Job.backoff)
j.claim("ann")
print(j.owner)
Job.retries = 3
print(j.retries, Job().retries)
