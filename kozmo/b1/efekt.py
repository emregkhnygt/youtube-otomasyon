PAY={'c':.3,'d':.5};KUYRUK=1.3
sus=lambda ne,B,S:[(ne('c','merkezi')-.1,ne('c','orada')-.1),(ne('d','sadece')-.6,ne('d','sadece')+1.2)]
def efekt(ne,B,S):
    L=[(ne('k','eski')-1.0,'vus',.8,1.0,800,5000),(ne('k','eski'),'kopf',.5),(ne('k','eski',1)-.15,'can',.14,72),(ne('b','yüzde')+.1,'kopf',.9),(ne('b','hepimiz'),'can',.12,60),(ne('c','merkezi'),'kopf',.7),(ne('d','sadece')-.55,'vus',1.1,1.8,600,6000),(ne('d','sadece')+1.25,'can',.2,84),(ne('e','mamutların')-.2,'mamut',.35),(ne('e','buz'),'can',.16,88),(ne('e','buz')+.12,'can',.13,93)]
    L+=[(ne('a','bir')-.2+i*.11,'can',.03,76+(i*5)%17,.4) for i in range(24)]
    L+=[(ne('d','sadece')-.5+i*.12,'tik',.35) for i in range(15)]
    return L
