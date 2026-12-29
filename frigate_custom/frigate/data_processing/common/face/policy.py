"""One track, two independent live observations, no stored identity as evidence."""
import math

class Pair:
    def __init__(self):
        self.first=None
        self.last=0.
        self.due=0.
        self.known=False

    def accept_frame(self,ts,now):
        if not math.isfinite(ts) or ts<=self.last or not -.1<=now-ts<=1.5 or now<self.due:
            return False
        self.last=ts
        return True

    def observe(self,ts,now,rank,unknown,known):
        prev,self.first=self.first,None
        if not rank or not rank[0] or not .70<=rank[1]<=1 or not .35<=rank[2]<=2 or not -.1<=now-ts<=1.5:
            self.due=now+(known if self.known else unknown)
            return None
        name,score,gap=rank
        if prev and prev[0]==name and .04<=ts-prev[3]<=1.5:
            self.due=now+known
            self.known=True
            return name,min(score,prev[1]),min(gap,prev[2])
        self.first=(name,score,gap,ts)
        self.due=0.
        return None
