class Job:
    owner = None
    def claim(self, who: str) -> None:
        self.owner = who

a = Job()
b = Job()
a.claim("ann")
Job.owner = "boss"
print(a.owner, b.owner, Job.owner, Job().owner)
