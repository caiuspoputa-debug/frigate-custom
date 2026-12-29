"""One attempt per resolution on the same frame. No external actions."""
def resolve(probe, fast_width, width, minimum, margin):
    def passes(choice):
        return (choice is not None and minimum is not None and margin is not None
                and minimum <= choice[1] <= 1 and margin < choice[2] <= 2)

    scaled = 0 < fast_width < width
    first = probe(fast_width if scaled else 0)
    if first is not None and first[0] == "ambiguous":
        return None, "ambiguous"
    if first is not None and passes(first[2]):
        return first, "fast" if scaled else "native"
    if not scaled:
        return None, "native_rejected"
    full = probe(0)
    if full is None or full[0] == "ambiguous" or not passes(full[2]):
        return None, "full_rejected"
    if first is not None:
        a,b = first[0],full[0]
        shared = max(0,min(a[2],b[2])-max(a[0],b[0]))*max(0,min(a[3],b[3])-max(a[1],b[1]))
        union = sum((x[2]-x[0])*(x[3]-x[1]) for x in (a,b))-shared
        if shared*2 < union or (first[2] and first[2][0] != full[2][0]):
            return None, "conflict"
    return full, "full"
