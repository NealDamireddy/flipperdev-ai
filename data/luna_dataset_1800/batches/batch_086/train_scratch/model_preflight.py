# Polygon midpoint insertion, movement clipping, and min/max vertex rules.
points=[(10,20),(50,20),(30,70)]; selected=0
next_index=(selected+1)%len(points)
mid=((points[selected][0]+points[next_index][0])//2,(points[selected][1]+points[next_index][1])//2)
points.insert(selected+1,mid); selected+=1
assert points==[(10,20),(30,20),(50,20),(30,70)] and selected==1
x,y=points[0]; y=min(100,y+5)
for _ in range(30): y=min(100,y+5)
assert y==100
# Dynamic list keeps selected ID across insert-after; deleting it selects its successor.
ids=[10,20,30,40]; selected=0; next_id=41
selected=1
ids.insert(selected+1,next_id); next_id+=1
assert ids==[10,20,41,30,40] and ids[selected]==20
ids.pop(selected)
assert ids[selected]==41
ids=[10,20,30,40]; selected=0; next_id=41
for _ in range(6): ids.insert(selected+1,next_id); next_id+=1
assert len(ids)==10 and ids[0]==10
selected=6; first=max(0,selected-5+1)
assert ids[selected]==41 and first==2 and ids[first:first+5]==[45,44,43,42,41]
# Per-page dashboard thresholds/focus stay isolated and satisfy a 5-point gap.
lows=[20,30,10]; highs=[70,80,60]; focus=[False,False,False]; page=0
lows[page]+=5; focus[page]=True
highs[page]-=5
page=1
assert (lows[0],highs[0],focus[0])==(25,65,True)
assert (lows[1],highs[1],focus[1])==(30,80,False)
for _ in range(30): highs[0]=min(100,max(lows[0]+5,highs[0]+5))
assert highs[0]==100 and highs[0]>=lows[0]+5
print('B086 model oracle checks passed')
