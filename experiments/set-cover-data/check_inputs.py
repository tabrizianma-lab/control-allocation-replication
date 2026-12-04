from pathlib import Path
import itertools, hashlib
D=Path(__file__).resolve().parent/'input'; matrices=[]
print('file rows cols edges shared_columns min_cost max_cost sha256')
for i in range(1,11):
 p=D/f'scp4{i}.txt'; raw=p.read_bytes(); t=iter(map(int,raw.split())); m,n=next(t),next(t); c=[next(t) for _ in range(n)]; assert min(c)>0; E=set(); counts=[0]*n
 for r in range(m):
  k=next(t); row=[next(t) for _ in range(k)]; assert k>0 and len(set(row))==k and min(row)>=1 and max(row)<=n
  for j in row: E.add((r,j)); counts[j-1]+=1
 assert next(t,None) is None; matrices.append(E); print(p.name,m,n,len(E),sum(x>1 for x in counts),min(c),max(c),hashlib.sha256(raw).hexdigest())
a=[len(x&y)/len(x|y) for x,y in itertools.combinations(matrices,2)]; print('indexed edge Jaccard max:',max(a),'pairs:',len(a)); assert max(a)<0.9
