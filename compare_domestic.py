"""Phan tich tuyen noi dia vs quoc te tu du lieu da lam sach (out/flights_clean.csv)."""
import os, pandas as pd, networkx as nx, json
os.makedirs("out_domestic", exist_ok=True)
c=pd.read_csv('out/flights_clean.csv'); n=pd.read_csv('out/nodes.csv').set_index('id')
c['cd']=c.estDepartureAirport.map(n.country); c['ca']=c.estArrivalAirport.map(n.country)
c['domestic']=c.cd==c.ca
e=pd.read_csv('out/edges_weighted.csv')
e['domestic']=e.src_id.map(n.country)==e.dst_id.map(n.country)
summary={'flights_total':len(c),'flights_domestic':int(c.domestic.sum()),
 'routes_total':len(e),'routes_domestic':int(e.domestic.sum())}
rows=[]
for country,g in c[c.domestic].groupby('cd'):
    if len(g)<300: continue
    U=nx.Graph()
    for (a,b),w in g.groupby(['estDepartureAirport','estArrivalAirport']).size().items():
        U.add_edge(a,b,weight=U[a][b]['weight']+w if U.has_edge(a,b) else w)
    L=U.subgraph(max(nx.connected_components(U),key=len))
    deg=dict(U.degree()); btw=nx.betweenness_centrality(L)
    hub=max(deg,key=deg.get); bh=max(btw,key=btw.get)
    rows.append(dict(country=country,flights=len(g),airports=U.number_of_nodes(),routes=U.number_of_edges(),
        density=round(nx.density(U),4),apl=round(nx.average_shortest_path_length(L),2),diameter=nx.diameter(L),
        clustering=round(nx.average_clustering(U),3),top_degree=f"{n.at[hub,'iata']} ({deg[hub]})",
        top_betweenness=n.at[bh,'iata'],hub_share=round(deg[hub]/(U.number_of_nodes()-1),2)))
df=pd.DataFrame(rows).sort_values('flights',ascending=False)
df.to_csv('out_domestic/domestic_networks_by_country.csv',index=False)
print(json.dumps(summary)); print(df.to_string(index=False))
