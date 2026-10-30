values=[-15,-12,-11,-8,-7,-6,-3,-2,-1,0,1,2,3,4,5,6,7,8,9,10,11,12,14,15]
counts=[sum(-16+i*4 <= v < -16+(i+1)*4 for v in values) for i in range(8)]
assert counts == [1,2,3,3,4,4,4,3] and sum(counts)==24
assert sum(counts[4:8])==15 and counts[4]==4
mask=1 << 4
assert mask == 0x10
rec=[0xA6,0x21,0x04,0x80,0x01,0x03,0x05,0x22,0,0x32,0x64,0,0x11,0x70,0x08,0x5C]
draft=rec.copy(); nibble_cursor=3; idx=nibble_cursor//2; shift=0
draft[idx]=(draft[idx]&~(0xF<<shift))|((((draft[idx]>>shift)&15)+1)&15)<<shift
assert draft[1]==0x22 and draft[0]==0xA6 and (draft[6]&0xF0)==0
rec=draft.copy(); draft=rec.copy(); nibble_cursor=12; idx=nibble_cursor//2; shift=4
draft[idx]=(draft[idx]&~(0xF<<shift))|((((draft[idx]>>shift)&15)+1)&15)<<shift
assert draft[6]==0x15 and (draft[6]&0xF0)!=0 and rec[6]==0x05
# Rejected commit leaves saved image intact; cancel discards the draft.
draft=rec.copy()
assert rec[1]==0x22 and rec[6]==0x05 and draft==rec
print('B084 model oracle checks passed')
