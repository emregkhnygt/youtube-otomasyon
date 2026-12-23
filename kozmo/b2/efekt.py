PAY={'a':.5,'d':.35};KUYRUK=1.4
sus=lambda ne,B,S:[(ne('k','buz')-.5,ne('k','buz')+.3),(ne('a','gece')-.1,ne('a','eksi')+.2)]
def efekt(ne,B,S):
    L=[(ne('k','buz')-.1,'can',.2,88),(ne('k','buz')+.05,'can',.16,95),(ne('k','evet'),'can',.14,83),(ne('a','dört'),'kopf',.7),(ne('a','gece')-.15,'vus',.9,1.0,3000,300),(ne('a','eksi'),'kopf',.6),(ne('a','eksi')+.1,'can',.14,91),(ne('b','uğramıyor'),'kopf',.5),(ne('b','koca')-.3,'can',.15,79),(ne('b','koca')-.18,'can',.13,86),(ne('c','iki',1),'can',.18,84),(ne('c','iki',1)+.1,'can',.15,88),(ne('d','küçülüyor')-.2,'vus',.7,1.4,2500,250),(ne('d','kuru')-.1,'can',.12,67),(ne('e','uzak')-.4,'vus',.7,.9,500,3000),(ne('e','oluyor'),'kopf',.8)]
    L+=[(ne('c','ama')+i*.15,'tik',.3) for i in range(20)]
    return L
