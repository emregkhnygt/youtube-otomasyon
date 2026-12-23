PAY={'d':.3};KUYRUK=1.4
sus=lambda ne,B,S:[(ne('k','satürn')-.4,ne('k','satürn')+.1)]
def efekt(ne,B,S): return [(ne('k','batar'),'kopf',.9),(ne('k','batar')+.05,'vus',.8,.9,2500,400),(ne('k','yüzer'),'can',.2,84),(ne('k','yüzer')+.1,'can',.14,91),(ne('a','büyük')-.2,'vus',.7,.7,300,2500),(ne('a','büyük')+.2,'kopf',.8),(ne('b','ama')-.1,'vus',.8,.9,500,5000),(ne('b','on'),'can',.18,79),(ne('c','toz'),'can',.12,96),(ne('c','dağ'),'kopf',1.0),(ne('d','yok'),'vus',.6,1.6,4000,300),(ne('e','sıradaki'),'vus',.6)]+[(ne('e','iki')+i*.09,'can',.04,76+(i*7)%19,.4) for i in range(16)]
