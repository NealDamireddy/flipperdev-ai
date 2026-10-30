# Independent expected-state reasoning for fixed app fixtures.
segments=[(1,10),(2,20),(3,30)]; selected=1; next_id=4; undo=None
undo=(segments.copy(),selected,next_id)
first=segments[selected][1]//2;second=segments[selected][1]-first
segments[selected]=(segments[selected][0],first);segments.insert(selected+1,(next_id,second));next_id+=1
assert segments==[(1,10),(2,10),(4,10),(3,30)] and sum(d for _,d in segments)==60
undo=(segments.copy(),selected,next_id); segments[selected],segments[selected+1]=segments[selected+1],segments[selected];selected+=1
assert segments==[(1,10),(4,10),(2,10),(3,30)] and sum(d for _,d in segments)==60
undo=(segments.copy(),selected,next_id); segments[selected]=(segments[selected][0],segments[selected][1]+segments[selected+1][1]);segments.pop(selected+1)
assert segments==[(1,10),(4,10),(2,40)] and sum(d for _,d in segments)==60
segments,selected,next_id=undo
assert segments==[(1,10),(4,10),(2,10),(3,30)] and selected==2 and sum(d for _,d in segments)==60
factors=[10,100,254]
def result_tenths(value,fr,to):return (value*factors[fr]*10+factors[to]//2)//factors[to]
assert result_tenths(25,1,2)==98
assert result_tenths(1,1,0)==100
assert result_tenths(999,2,0)==253746
print('B090 independent model-oracle checks passed')
