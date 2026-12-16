import pandas as pd, networkx as nx, numpy as np, json, collections
from networkx.algorithms import community as nxc
import os
D='./'; O=D+'out/'
# Dau vao: ket qua cua process_opensky.py (du lieu OpenSky da lam sach)
nodes=pd.read_csv(O+'nodes.csv',keep_default_na=False,na_values=['']); w=pd.read_csv(O+'edges_weighted.csv')
log=json.load(open(O+'cleaning_log.json',encoding='utf-8'))
log['unique_directed_edges']=len(w)
apx=nodes.set_index('id')
G=nx.DiGraph()
for e in w.itertuples(): G.add_edge(e.src_id,e.dst_id,weight=int(e.weight),airlines=int(e.airlines))
for n in G.nodes:
    a=apx.loc[n]; G.nodes[n].update(name=str(a['name']),city=str(a.city),country=str(a.country),iata=str(a.iata),lat=float(a.lat),lon=float(a.lon))
U=G.to_undirected()
for u,v in U.edges: U[u][v]['weight']=G.get_edge_data(u,v,{}).get('weight',0)+G.get_edge_data(v,u,{}).get('weight',0)
log['nodes']=G.number_of_nodes(); log['directed_edges']=G.number_of_edges(); log['undirected_edges']=U.number_of_edges()
log['density_directed']=nx.density(G); log['density_undirected']=nx.density(U)
log['reciprocity']=nx.reciprocity(G)
cc=sorted(nx.connected_components(U),key=len,reverse=True)
log['n_components']=len(cc); log['gcc_size']=len(cc[0]); log['gcc_ratio']=len(cc[0])/U.number_of_nodes()
log['n_scc']=nx.number_strongly_connected_components(G)
L=U.subgraph(cc[0]).copy()
log['avg_degree']=2*U.number_of_edges()/U.number_of_nodes()
log['avg_clustering']=nx.average_clustering(U); log['transitivity']=nx.transitivity(U)
log['assortativity']=nx.degree_assortativity_coefficient(U)
# path length, diameter on GCC (exact via BFS from all nodes ~3.3k fine)
dist=collections.Counter(); ecc={}
for s,dd in nx.all_pairs_shortest_path_length(L):
    ecc[s]=max(dd.values())
    for v in dd.values(): dist[v]+=1
del dist[0]
tot=sum(dist.values()); log['avg_path_length']=sum(k*c for k,c in dist.items())/tot
log['diameter']=max(ecc.values()); log['radius']=min(ecc.values())
log['path_hist']={int(k):int(c) for k,c in sorted(dist.items())}
per=[n for n in ecc if ecc[n]==log['diameter']]
a,b=None,None
for s in per:
    dd=nx.single_source_shortest_path_length(L,s); t=max(dd,key=dd.get)
    if dd[t]==log['diameter']: a,b=s,t;break
log['diameter_path']=[G.nodes[x]['iata']+' ('+G.nodes[x]['city']+')' for x in nx.shortest_path(L,a,b)]
# random baseline
R=nx.gnm_random_graph(L.number_of_nodes(),L.number_of_edges(),seed=1)
log['random_clustering']=nx.average_clustering(R)
log['random_apl_est']=np.log(L.number_of_nodes())/np.log(2*L.number_of_edges()/L.number_of_nodes())
# centralities
deg=dict(U.degree()); indeg=dict(G.in_degree()); outdeg=dict(G.out_degree())
dc=nx.degree_centrality(U)
bc=nx.betweenness_centrality(U,normalized=True)
clo=nx.closeness_centrality(L)
ev=nx.eigenvector_centrality(L,max_iter=1000)
pr=nx.pagerank(G,weight='weight')
h,au=nx.hits(G,max_iter=1000)
lcc=nx.clustering(U)
# communities
comm=nxc.louvain_communities(L,weight='weight',seed=42,resolution=1.0)
comm=sorted(comm,key=len,reverse=True)
log['louvain_n']=len(comm); log['modularity_louvain']=nxc.modularity(L,comm,weight='weight')
cm={n:i for i,c in enumerate(comm) for n in c}
lp=list(nxc.asyn_lpa_communities(L,weight='weight',seed=42))
log['lpa_n']=len(lp); log['modularity_lpa']=nxc.modularity(L,lp,weight='weight')
gm=list(nxc.greedy_modularity_communities(L,weight='weight'))
log['greedy_n']=len(gm); log['modularity_greedy']=nxc.modularity(L,gm,weight='weight')
# community descriptions: top countries
cdesc=[]
for i,c in enumerate(comm[:12]):
    cnt=collections.Counter(G.nodes[n]['country'] for n in c).most_common(4)
    hub=sorted(c,key=lambda n:-deg[n])[:5]
    cdesc.append({'id':i,'size':len(c),'countries':cnt,'hubs':[G.nodes[n]['iata'] for n in hub]})
log['communities']=cdesc
# table
rows=[]
for n in G.nodes:
    d=G.nodes[n]
    rows.append(dict(id=n,iata=d['iata'],name=d['name'],city=d['city'],country=d['country'],lat=d['lat'],lon=d['lon'],
      degree=deg[n],in_degree=indeg[n],out_degree=outdeg[n],degree_c=dc[n],betweenness=bc[n],closeness=clo.get(n,0),
      eigenvector=ev.get(n,0),pagerank=pr[n],hub=h[n],authority=au[n],clustering=lcc[n],community=cm.get(n,-1)))
T=pd.DataFrame(rows); T.to_csv(O+'airport_metrics.csv',index=False)
tops={}
for m in ['degree','betweenness','closeness','eigenvector','pagerank','hub','authority']:
    tops[m]=T.nlargest(10,m)[['iata','city','country',m]].to_dict('records')
log['tops']=tops
# anomaly: high betweenness relative to degree
T['b_rank']=T.betweenness.rank(ascending=False); T['d_rank']=T.degree.rank(ascending=False)
an=T[(T.b_rank<=60)].assign(gap=lambda x:x.d_rank-x.b_rank).nlargest(10,'gap')
log['bridge_anomaly']=an[['iata','city','country','degree','betweenness','d_rank','b_rank']].to_dict('records')
# correlations
log['spearman']=T[['degree','betweenness','closeness','eigenvector','pagerank','clustering']].corr(method='spearman').round(3).to_dict()
# degree distribution
dd=collections.Counter(deg.values()); log['degree_dist']={int(k):int(v) for k,v in sorted(dd.items())}
# power law fit (MLE, kmin=5)
ks=np.array([v for v in deg.values() if v>=5]); log['powerlaw_alpha']=1+len(ks)/np.sum(np.log(ks/4.5)); log['powerlaw_kmin']=5
# clustering vs degree
T['dbin']=pd.cut(T.degree,[0,1,2,4,8,16,32,64,128,256,1000])
log['ck']={str(k):float(v) for k,v in T.groupby('dbin',observed=True).clustering.mean().items()}
# robustness: random vs targeted removal
def robust(order,steps=40,frac=0.2):
    H=L.copy(); N=L.number_of_nodes(); res=[(0,1.0)]; k=int(N*frac/steps)
    for i in range(steps):
        H.remove_nodes_from(order[i*k:(i+1)*k])
        g=max((len(c) for c in nx.connected_components(H)),default=0); res.append(((i+1)*k/N,g/N))
    return res
rng=np.random.default_rng(0); nodes=list(L.nodes)
log['rob_random']=robust(list(rng.permutation(nodes)))
log['rob_degree']=robust(sorted(nodes,key=lambda n:-deg[n]))
log['rob_betw']=robust(sorted(nodes,key=lambda n:-bc[n]))
# country level
cnt=collections.Counter()
for u,v,d in G.edges(data=True):
    cu,cv=G.nodes[u]['country'],G.nodes[v]['country']
    if cu!=cv: cnt[(cu,cv)]+=d['weight']
log['intl_share']=sum(1 for u,v in G.edges if G.nodes[u]['country']!=G.nodes[v]['country'])/G.number_of_edges()
# Vietnam
vn=T[T.country=='Vietnam'].sort_values('degree',ascending=False)
log['vietnam']=vn[['iata','city','degree','betweenness','pagerank','community']].head(10).to_dict('records')
log['vietnam_rank']={r.iata:int((T.degree>r.degree).sum()+1) for r in vn.head(3).itertuples()}
json.dump(log,open(O+'results.json','w'),indent=1,default=str,ensure_ascii=False)
for n in G.nodes: G.nodes[n]['community']=cm.get(n,-1); G.nodes[n]['betweenness']=bc[n]; G.nodes[n]['pagerank']=pr[n]
nx.write_gexf(G,O+'air_network.gexf')
nx.write_graphml(G,O+'air_network.graphml')
w.to_csv(O+'edges_weighted.csv',index=False)
print(json.dumps({k:v for k,v in log.items() if k not in('path_hist','degree_dist','tops','spearman','rob_random','rob_degree','rob_betw','ck','communities','bridge_anomaly','vietnam')},indent=1,default=str,ensure_ascii=False))
