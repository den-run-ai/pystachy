class Job:
    owner = None
    def claim(self, who: str) -> None:
        self.owner = who

j1 = Job()
j2 = Job()
j1.claim("a")
print(j1.owner, j2.owner, Job.owner)
Job.owner = "default"
print(j1.owner, j2.owner)
j2.claim("b")
print(j2.owner, Job.owner)
