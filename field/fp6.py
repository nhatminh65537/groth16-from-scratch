from .fp import Fp, p
from .fp2 import Fp2, ksi

gamma_table = [
    [
        Fp2(Fp(8376118865763821496583973867626364092589906065868298776909617916018768340080), Fp(16469823323077808223889137241176536799009286646108169935659301613961712198316)), 
        Fp2(Fp(21575463638280843010398324269430826099269044274347216827212613867836435027261), Fp(10307601595873709700152284273816112264069230130616436755625194854815875713954)), 
        Fp2(Fp(2821565182194536844548159561693502659359617185244120367078079554186484126554), Fp(3505843767911556378687030309984248845540243509899259641013678093033130930403)), 
        Fp2(Fp(2581911344467009335267311115468803099551665605076196740867805258568234346338), Fp(19937756971775647987995932169929341994314640652964949448313374472400716661030)), 
        Fp2(Fp(685108087231508774477564247770172212460312782337200605669322048753928464687), Fp(8447204650696766136447902020341177575205426561248465145919723016860428151883)), 
        Fp2(Fp(7474034151359752514913406839843947591262155029321208079942598305488613827322), Fp(1601578746719946967481444322823703055270461791997401731416271065461845820140))
    ], [
        Fp2(Fp(21888242871839275220042445260109153167277707414472061641714758635765020556617), Fp(0)), 
        Fp2(Fp(21888242871839275220042445260109153167277707414472061641714758635765020556616), Fp(0)), 
        Fp2(Fp(21888242871839275222246405745257275088696311157297823662689037894645226208582), Fp(0)), 
        Fp2(Fp(2203960485148121921418603742825762020974279258880205651966), Fp(0)), 
        Fp2(Fp(2203960485148121921418603742825762020974279258880205651967), Fp(0)), 
        Fp2(Fp(1), Fp(0))
    ], [
        Fp2(Fp(11697423496358154304825782922584725312912383441159505038794027105778954184319), Fp(303847389135065887422783454877609941456349188919719272345083954437860409601)), 
        Fp2(Fp(3772000881919853776433695186713858239009073593817195771773381919316419345261), Fp(2236595495967245188281701248203181795121068902605861227855261137820944008926)), 
        Fp2(Fp(19066677689644738377698246183563772429336693972053703295610958340458742082029), Fp(18382399103927718843559375435273026243156067647398564021675359801612095278180)), 
        Fp2(Fp(5324479202449903542726783395506214481928257762400643279780343368557297135718), Fp(16208900380737693084919495127334387981393726419856888799917914180988844123039)), 
        Fp2(Fp(8941241848238582420466759817324047081148088512956452953208002715982955420483), Fp(10338197737521362862238855242243140895517409139741313354160881284257516364953)), 
        Fp2(Fp(7474034151359752514913406839843947591262155029321208079942598305488613827322), Fp(1601578746719946967481444322823703055270461791997401731416271065461845820140))
    ]
]
def gamma(i, j):
    return gamma_table[i - 1][j - 1]
for i in range(1, 4):
    for j in range(1, 7):
        assert gamma(i, j) == ksi ** (j*(p**i - 1) // 6)


class Fp6:
    def __init__(self, a=Fp2(), b=Fp2(), c=Fp2()):
        self.a : Fp2 = a
        self.b : Fp2 = b
        self.c : Fp2 = c

    def __add__(self, other):
        return Fp6(self.a + other.a, self.b + other.b, self.c + other.c)
    
    def __sub__(self, other):
        return Fp6(self.a - other.a, self.b - other.b, self.c - other.c)
    
    def __neg__(self):
        return Fp6(- self.a, - self.b, - self.c)
    
    def __mul__(self, other):
        aa = self.a * other.a
        bb = self.b * other.b
        cc = self.c * other.c

        ab = (self.a + self.b) * (other.a + other.b) - aa - bb
        bc = (self.b + self.c) * (other.b + other.c) - bb - cc
        ca = (self.a + self.c) * (other.a + other.c) - aa - cc

        return Fp6(aa + bc.mul_by_ksi(), ab + cc.mul_by_ksi(), ca + bb)    

    def inv(self):
        a2 = self.a * self.a
        b2 = self.b * self.b
        c2 = self.c * self.c

        ac = self.a * self.c
        ab = self.a * self.b
        bc = self.b * self.c

        t0 = a2 - bc.mul_by_ksi()
        t1 = c2.mul_by_ksi() - ab
        t2 = b2 - ac

        denominator = self.a * t0 + (self.c * t1 + self.b * t2).mul_by_ksi()

        return Fp6(t0 / denominator, t1 / denominator, t2 / denominator)
    
    def __pow__(self, exponent):
        if exponent < 0:
            return self.inv() ** (- exponent)
        result = Fp6(Fp2(Fp(1), Fp(0)), Fp2(Fp(0), Fp(0)), Fp2(Fp(0), Fp(0)))
        base = self
        while exponent > 0:
            if exponent & 1:
                result *= base
            base *= base
            exponent >>= 1

        return result
    
    def __truediv__(self, other):
        return self * other.inv()
    
    def __eq__(self, other):
        return self.a == other.a and self.b == other.b and self.c == other.c
    
    def __repr__(self):
        return f"Fp6({self.a}, {self.b}, {self.c})"
    
    def mul_by_v(self):
        return Fp6(self.c.mul_by_ksi(), self.a, self.b)
    
    def frobenius(self, e=1):
        return Fp6(self.a.frobenius(e), self.b.frobenius(e) * gamma(e, 2), self.c.frobenius(e) * gamma(e, 4))
    

if __name__ == "__main__":
    a = Fp6(Fp2(Fp(int("1")), Fp(int("2"))), Fp2(Fp(int("3")), Fp(int("4"))), Fp2(Fp(int("5")), Fp(int("6"))))
    b = Fp6(Fp2(Fp(int("7")), Fp(int("8"))), Fp2(Fp(int("9")), Fp(int("1"))), Fp2(Fp(int("2")), Fp(int("3"))))
    print(f"{a = }")
    print(f"{b = }")
    print(f"{a + b = }")
    print(f"{a - b = }")
    print(f"{a * b = }")
    print(f"{a.mul_by_v() = }")
    print(f"{a ** 3 = }")
    print(f"{a.inv() = }")
    print(f"{a / b = }")

    print("a * a^-1 =", a * a.inv())
    print("a * b / b =", a * b / b)

    print(f"{a.frobenius() = }")
    print(f"{a ** p = }")

