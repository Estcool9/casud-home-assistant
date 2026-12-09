"""Generate original transparent bin icons without external images."""
import math
import struct
import zlib
from pathlib import Path

def png(size, path):
    pixels=bytearray(size*size*4)
    for y in range(size):
        for x in range(size):
            a,b=x*256/size,y*256/size
            color=(0,0,0,0)
            if (a-128)**2+(b-128)**2<=118**2:
                color=(237,246,240,255)
            for cx,base,shade in ((88,(29,142,79,255),(22,112,62,255)),(168,(237,181,28,255),(183,131,16,255))):
                if 82<=b<=199 and abs(a-cx)<=36-(b-82)*0.07:color=base
                if 88<=b<=95 and abs(a-cx)<35:color=shade
                if 64<=b<=82 and abs(a-cx)<=41:color=shade
                if 55<=b<=64 and abs(a-cx)<=15:color=shade
                if 199<b<=211 and (abs(a-cx-20)<=7 or abs(a-cx+20)<=7):color=(48,58,56,255)
                if 105<=b<=183 and abs(a-cx)<3:color=shade
            i=(y*size+x)*4;pixels[i:i+4]=bytes(color)
    def chunk(t,data):return struct.pack('>I',len(data))+t+data+struct.pack('>I',zlib.crc32(t+data)&0xffffffff)
    rows=b''.join(b'\x00'+pixels[y*size*4:(y+1)*size*4] for y in range(size))
    path.write_bytes(b'\x89PNG\r\n\x1a\n'+chunk(b'IHDR',struct.pack('>IIBBBBB',size,size,8,6,0,0,0))+chunk(b'IDAT',zlib.compress(rows,9))+chunk(b'IEND',b''))
base=Path(__file__).resolve().parents[1]/'custom_components'/'casud'/'brand'
base.mkdir(parents=True,exist_ok=True)
png(256,base/'icon.png')
png(512,base/'icon@2x.png')

