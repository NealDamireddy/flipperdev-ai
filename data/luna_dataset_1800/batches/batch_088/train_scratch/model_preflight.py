from collections import deque
W,H=10,8; walls=[0,0x20,0x20,0xE0,0x80,0,0x1C,0x10]
def blocked(x,y): return bool((walls[y]>>x)&1)
q=deque([(0,0)]); dist={(0,0):0}
while q:
 x,y=q.popleft()
 for nx,ny in ((x,y-1),(x+1,y),(x,y+1),(x-1,y)):
  if 0<=nx<W and 0<=ny<H and not blocked(nx,ny) and (nx,ny) not in dist:
   dist[(nx,ny)]=dist[(x,y)]+1;q.append((nx,ny))
assert dist[(9,7)]==16 and (5,1) not in dist
points=[(10,20),(35,45),(65,55),(90,80)]
def interp(x):
 if x<=points[0][0]:return points[0][1]
 if x>=points[-1][0]:return points[-1][1]
 for (x0,y0),(x1,y1) in zip(points,points[1:]):
  if x<=x1:return y0+((x-x0)*(y1-y0))//(x1-x0)
assert [interp(x) for x in (0,20,50,80,100)]==[20,30,50,70,80]
# Move x of point 1 left while enforcing a five-unit separation.
for _ in range(5): points[1]=(max(points[0][0]+5,points[1][0]-5),points[1][1])
assert [p[0] for p in points]==[10,15,65,90]
bitmap=[0x18,0x18,0x18,0x7E,0xFF,0x7E,0x3C,0x18]
rot=[0]*8
for y,row in enumerate(bitmap):
 for x in range(8):
  if row & (1<<x): rot[x] |= 1<<(7-y)
assert rot==[0x08,0x1C,0x1E,0xFF,0xFF,0x1E,0x1C,0x08]
assert bitmap[0]^1==0x19 and bitmap[0]==0x18
print('B088 model-oracle checks passed')
