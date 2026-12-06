from .core import *
class Solitaire(Game):
    def start(self):
        self.start_round();self.stock=self.shuffled();self.columns=[[self.stock.pop() for _ in range(k+1)] for k in range(7)];self.hidden=list(range(7));self.found={s:[] for s in SUITS};self.waste=[];self.phase='build'
    def sources(self):
        if self.waste:yield -1,len(self.waste)-1,[self.waste[-1]]
        for i,col in enumerate(self.columns):
            for k in range(self.hidden[i],len(col)):
                cs=col[k:]
                if all(low(b)==low(a)-1 and red(a)!=red(b) for a,b in zip(cs,cs[1:])):yield i,k,cs
    def actions(self,i):
        out=[]
        for src,k,cs in self.sources():
            c=cs[0];source='waste' if src<0 else f'column {src+1}'
            if len(cs)==1 and low(c)==len(self.found[c[1]])+1:out.append(action('foundation',f'{cardtext(c)} from {source} → foundation',source=src,slot=k))
            for j,p in enumerate(self.columns):
                if j==src:continue
                if (not p and c[0]=='K') or (p and low(c)==low(p[-1])-1 and red(c)!=red(p[-1])):out.append(action('move',f'{cardtext(c)} from {source} → column {j+1}',source=src,slot=k,target=j))
        if self.stock:out.append(action('draw','Turn up to three stock cards'))
        elif self.waste:out.append(action('recycle','Recycle waste'))
        return out+[action('quit','End unsolved game')]
    def apply(self,i,a):
        t=a['type']
        if t=='quit':self.end([]);return
        if t=='draw':
            for _ in range(min(3,len(self.stock))):self.waste.append(self.stock.pop())
            return
        if t=='recycle':self.stock=self.waste[::-1];self.waste=[];return
        src,k=a['source'],a['slot'];pile=self.waste if src<0 else self.columns[src];cs=pile[k:];del pile[k:]
        if src>=0 and len(pile)<=self.hidden[src]:self.hidden[src]=max(0,len(pile)-1)
        if t=='foundation':self.found[cs[0][1]]+=cs;self.points=[sum(map(len,self.found.values()))]
        else:self.columns[a['target']]+=cs
        if self.points[0]==52:self.end([0])
    def public(self):return {'Tableau':[['?' if k<self.hidden[i] else c for k,c in enumerate(p)] for i,p in enumerate(self.columns)],'Foundations':self.found,'Waste':self.waste[-3:],'Waste size':len(self.waste)}
