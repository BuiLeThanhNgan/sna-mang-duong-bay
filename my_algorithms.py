"""
TU CAI DAT cac thuat toan SNA bang Python thuan (khong dung NetworkX).
Do thi bieu dien bang danh sach ke: adj[u] = {v: weight, ...}

Gom:
  - bfs_distances      : BFS tu mot dinh (do thi khong trong so)
  - path_statistics    : do dai duong di trung binh, duong kinh, ban kinh, phan phoi do dai
  - degree_centrality  : bac chuan hoa deg/(n-1)
  - closeness          : (r-1)/tong khoang cach, hieu chinh Wasserman-Faust cho do thi khong lien thong
  - brandes_betweenness: thuat toan Brandes (2001), O(n*m)
  - eigenvector        : lap luy thua x <- x + A x, chuan hoa L2
  - pagerank           : lap luy thua co he so tat d = 0.85, xu ly dinh "cut" (dangling)
  - hits               : lap luy thua hub / authority (Kleinberg 1999)
  - clustering         : he so phan cum cuc bo, trung binh va transitivity
  - density
  - modularity         : Q cua mot phan hoach
  - louvain            : phat hien cong dong Louvain (Blondel 2008): di chuyen cuc bo + gop sieu dinh
  - nmi                : Normalized Mutual Information giua hai phan hoach
"""
from collections import deque
import math


# ---------------------------------------------------------------- tien ich
def undirected(adj):
    """Chuyen do thi co huong sang vo huong, cong trong so hai chieu."""
    u = {v: {} for v in adj}
    for a, nb in adj.items():
        for b, w in nb.items():
            if a == b:
                continue
            u.setdefault(b, {})
            u[a][b] = u[a].get(b, 0) + w
            u[b][a] = u[b].get(a, 0) + w
    return u


def density(adj, directed=False):
    n = len(adj)
    m = sum(len(nb) for nb in adj.values())
    if not directed:
        m //= 2
        return 2 * m / (n * (n - 1))
    return m / (n * (n - 1))


# ---------------------------------------------------------------- BFS
def bfs_distances(adj, s):
    """Khoang cach (so chang) tu s toi moi dinh den duoc."""
    dist = {s: 0}
    q = deque([s])
    while q:
        u = q.popleft()
        for v in adj[u]:
            if v not in dist:
                dist[v] = dist[u] + 1
                q.append(v)
    return dist


def connected_components(adj):
    seen, comps = set(), []
    for s in adj:
        if s not in seen:
            c = set(bfs_distances(adj, s))
            seen |= c
            comps.append(c)
    return sorted(comps, key=len, reverse=True)


def path_statistics(adj):
    """BFS tu moi dinh (do thi lien thong): APL, duong kinh, ban kinh, histogram."""
    n = len(adj)
    total, hist, ecc = 0, {}, {}
    for s in adj:
        d = bfs_distances(adj, s)
        ecc[s] = max(d.values())
        for t, k in d.items():
            if t != s:
                total += k
                hist[k] = hist.get(k, 0) + 1
    return {"avg_path_length": total / (n * (n - 1)), "diameter": max(ecc.values()),
            "radius": min(ecc.values()), "hist": dict(sorted(hist.items()))}


# ---------------------------------------------------------------- do do trung tam
def degree_centrality(adj):
    n = len(adj)
    return {v: len(nb) / (n - 1) for v, nb in adj.items()}


def closeness(adj):
    n = len(adj)
    out = {}
    for s in adj:
        d = bfs_distances(adj, s)
        tot, r = sum(d.values()), len(d)
        out[s] = ((r - 1) / tot) * ((r - 1) / (n - 1)) if tot > 0 and n > 1 else 0.0
    return out


def brandes_betweenness(adj, normalized=True):
    """Brandes (2001) cho do thi vo huong khong trong so."""
    bc = dict.fromkeys(adj, 0.0)
    for s in adj:
        # 1) BFS: dem so duong ngan nhat sigma va ghi lai cac dinh truoc
        stack, pred = [], {v: [] for v in adj}
        sigma = dict.fromkeys(adj, 0); sigma[s] = 1
        dist = {s: 0}
        q = deque([s])
        while q:
            v = q.popleft(); stack.append(v)
            for w in adj[v]:
                if w not in dist:
                    dist[w] = dist[v] + 1; q.append(w)
                if dist[w] == dist[v] + 1:
                    sigma[w] += sigma[v]; pred[w].append(v)
        # 2) Lan nguoc: tich luy phu thuoc delta
        delta = dict.fromkeys(adj, 0.0)
        while stack:
            w = stack.pop()
            for v in pred[w]:
                delta[v] += sigma[v] / sigma[w] * (1 + delta[w])
            if w != s:
                bc[w] += delta[w]
    n = len(adj)
    # moi cap (s,t) duoc dem 2 lan trong do thi vo huong
    scale = 1 / ((n - 1) * (n - 2)) if normalized and n > 2 else 0.5
    return {v: x * scale for v, x in bc.items()}


def eigenvector(adj, max_iter=1000, tol=1e-6):
    n = len(adj)
    x = dict.fromkeys(adj, 1 / n)
    for _ in range(max_iter):
        last = x
        x = {v: last[v] + sum(last[u] for u in adj[v]) for v in adj}   # x <- (A + I) x
        norm = math.sqrt(sum(val * val for val in x.values())) or 1
        x = {v: val / norm for v, val in x.items()}
        if sum(abs(x[v] - last[v]) for v in x) < n * tol:
            return x
    raise RuntimeError("eigenvector khong hoi tu")


def pagerank(adj, alpha=0.85, max_iter=100, tol=1e-6):
    """adj co huong, trong so = so chuyen bay."""
    nodes = list(adj); n = len(nodes)
    out_w = {v: sum(adj[v].values()) for v in nodes}
    x = dict.fromkeys(nodes, 1 / n)
    for _ in range(max_iter):
        last = x
        dangling = alpha * sum(last[v] for v in nodes if out_w[v] == 0) / n
        x = dict.fromkeys(nodes, (1 - alpha) / n + dangling)
        for v in nodes:
            if out_w[v]:
                share = alpha * last[v] / out_w[v]
                for u, w in adj[v].items():
                    x[u] += share * w
        if sum(abs(x[v] - last[v]) for v in nodes) < n * tol:
            return x
    raise RuntimeError("pagerank khong hoi tu")


def hits(adj, max_iter=1000, tol=1e-10):
    """adj co huong co trong so. Tra ve (hub, authority), moi vector co tong = 1."""
    nodes = list(adj)
    inc = {v: {} for v in nodes}
    for u, nb in adj.items():
        for v, w in nb.items():
            inc[v][u] = w
    h = dict.fromkeys(nodes, 1.0)
    for _ in range(max_iter):
        a = {v: sum(h[u] * w for u, w in inc[v].items()) for v in nodes}      # a = A^T h
        h_new = {v: sum(a[u] * w for u, w in adj[v].items()) for v in nodes}  # h = A a
        m = max(h_new.values()) or 1
        h_new = {v: x / m for v, x in h_new.items()}
        if sum(abs(h_new[v] - h[v]) for v in nodes) < tol:
            h = h_new; break
        h = h_new
    a = {v: sum(h[u] * w for u, w in inc[v].items()) for v in nodes}
    sh, sa = sum(h.values()), sum(a.values())
    return {v: x / sh for v, x in h.items()}, {v: x / sa for v, x in a.items()}


def clustering(adj):
    """He so phan cum cuc bo (khong trong so), trung binh va transitivity."""
    local, tri_total, triples = {}, 0, 0
    for v, nb in adj.items():
        k = len(nb)
        if k < 2:
            local[v] = 0.0; continue
        nbs = list(nb)
        links = sum(1 for i in range(k) for j in range(i + 1, k) if nbs[j] in adj[nbs[i]])
        local[v] = 2 * links / (k * (k - 1))
        tri_total += links; triples += k * (k - 1) / 2
    return local, sum(local.values()) / len(local), tri_total / triples


def modularity(adj, communities, weight=True):
    """Q = sum_c [ L_c/m - (d_c/2m)^2 ]  (do thi vo huong, co hoac khong trong so)."""
    w = (lambda a, b: adj[a][b]) if weight else (lambda a, b: 1)
    m2 = sum(w(a, b) for a in adj for b in adj[a])           # = 2m
    q = 0.0
    for c in communities:
        c = set(c)
        inner = sum(w(a, b) for a in c for b in adj[a] if b in c)   # = 2 L_c
        deg = sum(w(a, b) for a in c for b in adj[a])
        q += inner / m2 - (deg / m2) ** 2
    return q


# ---------------------------------------------------------------- Louvain (Blondel et al., 2008)
def _one_level(adj, node_w, m2, resolution, rng):
    """Pha 1 - di chuyen cuc bo: lan luot dua tung dinh sang cong dong lang gieng
    lam modularity tang nhieu nhat, lap den khi khong con dinh nao di chuyen.
    adj[u] = {v: w} (co the co khuyen u-u), node_w[u] = tong trong so canh ke cua u (bac co trong so).
    Tra ve dict dinh -> nhan cong dong."""
    comm = {u: u for u in adj}                    # ban dau moi dinh la mot cong dong
    tot = dict(node_w)                            # Sigma_tot: tong bac cua cong dong
    order = list(adj)
    improved_any = False
    while True:
        moved = 0
        rng.shuffle(order)                        # thu tu ngau nhien (giong NetworkX, co seed)
        for u in order:
            cu, ku = comm[u], node_w[u]
            # trong so tu u toi tung cong dong lang gieng
            links = {}
            for v, w in adj[u].items():
                if v != u:
                    links[comm[v]] = links.get(comm[v], 0.0) + w
            # tam thoi bo u ra khoi cong dong hien tai
            tot[cu] -= ku
            best_c = cu
            best_gain = links.get(cu, 0.0) - resolution * tot[cu] * ku / m2
            # Delta Q (bo he so chung 1/m) khi dua u vao cong dong c: k_{u,in} - gamma * Sigma_tot * k_u / 2m
            for c, k_in in links.items():
                gain = k_in - resolution * tot[c] * ku / m2
                if gain > best_gain + 1e-12:
                    best_c, best_gain = c, gain
            tot[best_c] += ku
            if best_c != cu:
                comm[u] = best_c
                moved += 1
        if moved == 0:
            break
        improved_any = True
    return comm, improved_any


def _aggregate(adj, comm):
    """Pha 2 - gop moi cong dong thanh mot sieu dinh; canh giua sieu dinh = tong trong so canh giua hai cong dong
    (canh noi bo thanh khuyen)."""
    new = {}
    for u, nb in adj.items():
        cu = comm[u]
        new.setdefault(cu, {})
        for v, w in nb.items():
            cv = comm[v]
            new[cu][cv] = new[cu].get(cv, 0.0) + w
    return new


def louvain(adj, resolution=1.0, seed=42, return_levels=False):
    """Thuat toan Louvain tu cai dat cho do thi vo huong co trong so (adj doi xung).
    Lap 2 pha: (1) di chuyen cuc bo toi uu modularity, (2) gop cong dong thanh sieu dinh,
    cho den khi pha 1 khong con cai thien. Tra ve list cac tap dinh (cong dong) cua do thi goc."""
    import random
    rng = random.Random(seed)
    g = {u: dict(nb) for u, nb in adj.items()}
    m2 = sum(w for nb in g.values() for w in nb.values())         # = 2m
    members = {u: {u} for u in g}                                  # sieu dinh -> tap dinh goc
    levels = []
    while True:
        # bac co trong so; khuyen cua sieu dinh da luu 2*L_c (adj doi xung) nen bac = tong hang
        node_w = {u: sum(nb.values()) for u, nb in g.items()}
        comm, improved = _one_level(g, node_w, m2, resolution, rng)
        if not improved:
            break
        # don lai nhan, gom dinh goc
        new_members = {}
        for u, c in comm.items():
            new_members.setdefault(c, set()).update(members[u])
        levels.append([set(s) for s in new_members.values()])
        g = _aggregate(g, comm)
        members = new_members
        if len(g) == 1:
            break
    result = [set(s) for s in members.values()]
    return (result, levels) if return_levels else result


def nmi(part_a, part_b):
    """Normalized Mutual Information giua hai phan hoach (do giong nhau, 1 = trung khop hoan toan)."""
    la = {v: i for i, c in enumerate(part_a) for v in c}
    lb = {v: i for i, c in enumerate(part_b) for v in c}
    nodes = [v for v in la if v in lb]
    n = len(nodes)
    ca, cb, cab = {}, {}, {}
    for v in nodes:
        a, b = la[v], lb[v]
        ca[a] = ca.get(a, 0) + 1
        cb[b] = cb.get(b, 0) + 1
        cab[(a, b)] = cab.get((a, b), 0) + 1
    h = lambda cnt: -sum(c / n * math.log(c / n) for c in cnt.values())
    ha, hb = h(ca), h(cb)
    mi = sum(c / n * math.log(c * n / (ca[a] * cb[b])) for (a, b), c in cab.items())
    return 1.0 if ha + hb == 0 else 2 * mi / (ha + hb)
