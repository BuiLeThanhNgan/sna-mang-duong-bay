import pandas as pd, json, numpy as np, networkx as nx, matplotlib
matplotlib.use('Agg'); import matplotlib.pyplot as plt
from matplotlib.collections import LineCollection
O='out/'; T=pd.read_csv(O+'airport_metrics.csv'); E=pd.read_csv(O+'edges_weighted.csv'); L=json.load(open(O+'results.json'))
CAT=['#2a78d6','#eb6834','#1baf7a','#eda100','#e87ba4','#008300','#6250d6','#e34948']
INK='#0b0b0b'; INK2='#52514e'; GRID='#e4e3df'; GRAY='#b9b8b2'
plt.rcParams.update({'font.family':'DejaVu Sans','font.size':10,'axes.edgecolor':GRAY,'axes.labelcolor':INK2,'xtick.color':INK2,'ytick.color':INK2,
 'axes.spines.top':False,'axes.spines.right':False,'axes.grid':True,'grid.color':GRID,'grid.linewidth':.6,'axes.titleweight':'bold','axes.titlesize':12,'figure.dpi':150,'savefig.bbox':'tight'})
pos=T.set_index('id')[['lon','lat']]
names={0:'Châu Âu',1:'Mỹ – miền Đông & Trung',2:'Mỹ – miền Tây',3:'Châu Á – Trung Đông',4:'Canada',5:'Úc – New Zealand',6:'Mỹ Latinh',7:'Bồ Đào Nha (nội địa)'}
# 1 map
fig,ax=plt.subplots(figsize=(14,7)); ax.grid(False); ax.set_axis_off()
und=E[E.src_id<E.dst_id]; segs=[]
for s,d in zip(und.src_id,und.dst_id):
    a,b=pos.loc[s],pos.loc[d]
    if abs(a.lon-b.lon)<180: segs.append([(a.lon,a.lat),(b.lon,b.lat)])
ax.add_collection(LineCollection(segs,colors='#2a78d6',linewidths=.15,alpha=.12))
other=T[(T.community>7)|(T.community<0)]; ax.scatter(other.lon,other.lat,s=3,c=GRAY,lw=0)
for c in range(min(8,len(names))):
    s=T[T.community==c]; ax.scatter(s.lon,s.lat,s=4+s.degree*.5,c=CAT[c],lw=.3,edgecolors='white',label=names[c],alpha=.9)
for r in T.nlargest(12,'betweenness').itertuples(): ax.annotate(r.iata,(r.lon,r.lat),xytext=(3,3),textcoords='offset points',fontsize=8,color=INK,weight='bold')
ax.set_xlim(-170,180); ax.set_ylim(-50,75)
ax.legend(loc='lower left',frameon=False,markerscale=1.5,fontsize=9,ncol=2,title='Cộng đồng (Louvain)')
fm=lambda x:f'{x:,}'.replace(',','.')
ax.set_title(f"Mạng lưới đường bay quan sát qua OpenSky – {fm(L['nodes'])} sân bay, {fm(L['undirected_edges'])} cặp tuyến, 08–10/10/2026",loc='left')
fig.savefig(O+'fig1_world_map.png'); plt.close()
# 2 degree CCDF
deg=T.degree.values; k=np.sort(np.unique(deg)); ccdf=[(deg>=x).mean() for x in k]
fig,ax=plt.subplots(1,2,figsize=(11,4))
dd=L['degree_dist']; ax[0].bar([int(x) for x in dd][:40],list(dd.values())[:40],color=CAT[0],width=.8)
ax[0].set_xlabel('Bậc k'); ax[0].set_ylabel('Số sân bay'); ax[0].set_title('Phân phối bậc (k ≤ 40)',loc='left')
ax[1].loglog(k,ccdf,'o',ms=3,color=CAT[0]); a=L['powerlaw_alpha']
xx=np.array([5,250]); ax[1].loglog(xx,(deg>=5).mean()*(xx/5)**(1-a),'--',color=CAT[1],lw=2,label=f'Luật lũy thừa α ≈ {a:.2f}')
ax[1].set_xlabel('Bậc k (log)'); ax[1].set_ylabel('P(K ≥ k) (log)'); ax[1].set_title('Phân phối tích lũy bù (log-log)',loc='left'); ax[1].legend(frameon=False)
fig.savefig(O+'fig2_degree.png'); plt.close()
# 3 path length
ph=L['path_hist']; tot=sum(ph.values())
fig,ax=plt.subplots(figsize=(7,3.6)); ax.bar([int(x) for x in ph],[v/tot*100 for v in ph.values()],color=CAT[0],width=.7)
for x,v in ph.items():
    if v/tot>.01: ax.text(int(x),v/tot*100+.6,f'{v/tot*100:.1f}%',ha='center',fontsize=8,color=INK2)
ax.set_xlabel('Số chặng bay (độ dài đường đi ngắn nhất)'); ax.set_ylabel('% cặp sân bay'); ax.set_xticks(range(1,13))
ax.set_title(f'Phân phối độ dài đường đi – trung bình {L["avg_path_length"]:.2f}, đường kính {L["diameter"]}',loc='left')
fig.savefig(O+'fig3_path.png'); plt.close()
# 4 C(k)
fig,ax=plt.subplots(figsize=(7,3.6)); g=T[T.degree>1].groupby('degree').clustering.mean()
ax.loglog(g.index,g.values,'o',ms=3,color=CAT[0],alpha=.6,label='Trung bình C theo từng k')
m,b=np.polyfit(np.log(g.index),np.log(g.values+1e-9),1); xx=np.array([2,250]); ax.loglog(xx,np.exp(b)*xx**m,'--',color=CAT[1],lw=2,label=f'C(k) ∝ k^{m:.2f}')
ax.set_xlabel('Bậc k'); ax.set_ylabel('Hệ số phân cụm C(k)'); ax.set_title('Hệ số phân cụm giảm theo bậc → cấu trúc phân cấp',loc='left'); ax.legend(frameon=False)
fig.savefig(O+'fig4_clustering.png'); plt.close(); L['ck_slope']=m
# 5 top centralities
ms=[('degree','Degree'),('betweenness','Betweenness'),('closeness','Closeness'),('eigenvector','Eigenvector'),('pagerank','PageRank'),('authority','HITS Authority')]
fig,axs=plt.subplots(2,3,figsize=(13,7))
for ax,(m,t) in zip(axs.flat,ms):
    s=T.nlargest(10,m).iloc[::-1]; ax.barh(s.iata+' · '+s.city.str.split(' (',regex=False).str[0].str.split('-').str[0].str[:14],s[m],color=CAT[0],height=.65); ax.set_title(t,loc='left'); ax.grid(axis='y',visible=False); ax.tick_params(labelsize=8)
fig.suptitle('Top 10 sân bay theo từng độ đo trung tâm',x=.01,ha='left',weight='bold'); fig.tight_layout(); fig.savefig(O+'fig5_top_centrality.png'); plt.close()
# 6 spearman heatmap
cols=['degree','betweenness','closeness','eigenvector','pagerank','clustering']; C=T[cols].corr('spearman')
fig,ax=plt.subplots(figsize=(6,5)); ax.grid(False); im=ax.imshow(C,cmap='RdBu_r',vmin=-1,vmax=1)
ax.set_xticks(range(6),cols,rotation=35,ha='right'); ax.set_yticks(range(6),cols)
for i in range(6):
    for j in range(6): ax.text(j,i,f'{C.iloc[i,j]:.2f}',ha='center',va='center',fontsize=8,color='white' if abs(C.iloc[i,j])>.6 else INK)
fig.colorbar(im,shrink=.8); ax.set_title('Tương quan Spearman giữa các độ đo',loc='left'); fig.savefig(O+'fig6_corr.png'); plt.close()
# 7 robustness
fig,ax=plt.subplots(figsize=(7,4))
for key,lab,c in [('rob_random','Gỡ ngẫu nhiên',CAT[2]),('rob_degree','Tấn công theo Degree',CAT[1]),('rob_betw','Tấn công theo Betweenness',CAT[7])]:
    x,y=zip(*L[key]); ax.plot(np.array(x)*100,np.array(y)*100,lw=2,color=c,label=lab)
ax.set_xlabel('% sân bay bị loại bỏ'); ax.set_ylabel('% sân bay còn trong thành phần lớn nhất'); ax.legend(frameon=False)
ax.set_title('Khả năng chống chịu của mạng lưới',loc='left'); fig.savefig(O+'fig7_robust.png'); plt.close()
# 8 hub network (top 120 degree) spring layout
G=nx.read_gexf(O+'air_network.gexf'); U=G.to_undirected()
top=T.nlargest(120,'degree'); ids=[str(i) for i in top.id]; H=U.subgraph(ids)
p=nx.spring_layout(H,k=.35,seed=3,iterations=200)
fig,ax=plt.subplots(figsize=(11,9)); ax.set_axis_off()
nx.draw_networkx_edges(H,p,ax=ax,width=.25,alpha=.25,edge_color=GRAY)
cm=top.set_index(top.id.astype(str)).community
nx.draw_networkx_nodes(H,p,ax=ax,node_size=[top.set_index(top.id.astype(str)).betweenness[n]*6000+20 for n in H],
  node_color=[CAT[cm[n]] if 0<=cm[n]<8 else GRAY for n in H],edgecolors='white',linewidths=.6)
nx.draw_networkx_labels(H,p,{n:H.nodes[n]['iata'] for n in H},font_size=6,ax=ax)
ax.set_title('120 sân bay lớn nhất: kích thước = Betweenness, màu = cộng đồng',loc='left',weight='bold')
for c in range(min(7,len(names))): ax.scatter([],[],c=CAT[c],label=names[c],s=40)
ax.legend(frameon=False,loc='lower left',fontsize=8); fig.savefig(O+'fig8_hub_network.png'); plt.close()
# 9 vietnam ego
vn=T[T.country=='Vietnam']; sgn=str(T[T.iata=='HAN'].id.iloc[0])
Ego=nx.ego_graph(U,sgn,radius=1); p=nx.spring_layout(Ego,seed=5,k=.6)
fig,ax=plt.subplots(figsize=(9,7.5)); ax.set_axis_off()
nx.draw_networkx_edges(Ego,p,ax=ax,width=.4,alpha=.3,edge_color=GRAY)
col=[CAT[1] if Ego.nodes[n]['country']=='Vietnam' else CAT[0] for n in Ego]
sz=[60+U.degree(n)*3 for n in Ego]
nx.draw_networkx_nodes(Ego,p,ax=ax,node_color=col,node_size=sz,edgecolors='white',linewidths=.6)
nx.draw_networkx_labels(Ego,p,{n:Ego.nodes[n]['iata'] for n in Ego},font_size=7,ax=ax)
ax.scatter([],[],c=CAT[1],label='Sân bay Việt Nam'); ax.scatter([],[],c=CAT[0],label='Sân bay nước ngoài'); ax.legend(frameon=False,loc='lower left')
ax.set_title(f'Mạng ego của Nội Bài ({Ego.nodes[sgn]["iata"]}): {Ego.number_of_nodes()-1} điểm đến bay thẳng',loc='left',weight='bold')
fig.savefig(O+'fig9_sgn_ego.png'); plt.close()
json.dump(L,open(O+'results.json','w'),indent=1,ensure_ascii=False,default=str)
print('ok')
