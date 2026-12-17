"""An original, deterministic, text-free editorial cartoon; Python standard library only."""
import os
import math
import struct
import binascii
import zlib

SS = 2
SIZE = 1024
W = H = SIZE * SS
INK = (58, 40, 30)
WALL = (252, 240, 216)
FLOOR = (198, 142, 92)
TEAL = (38, 122, 128)
DEEP = (28, 94, 102)
LIGHT = (74, 158, 160)
GOLD = (232, 168, 76)
OCHRE = (205, 132, 52)
CREAM = (252, 232, 196)
WHITE = (255, 253, 245)
FLUFF_SHADE = (205, 220, 232)
canvas = bytearray(W * H * 3)


def fill(color):
    canvas[:] = bytes(color) * (W * H)


def _span(y, x0, x1, color):
    if 0 <= y < H:
        x0, x1 = max(0, x0), min(W, x1)
        if x1 > x0:
            start = (y * W + x0) * 3
            canvas[start:start + (x1 - x0) * 3] = bytes(color) * (x1 - x0)


def rect(x0, y0, x1, y1, color, outline=None, width=7):
    if outline is not None:
        rect(x0, y0, x1, y1, outline)
        rect(x0 + width, y0 + width, x1 - width, y1 - width, color)
        return
    left, right = round(x0 * SS), round(x1 * SS)
    for y in range(max(0, round(y0 * SS)), min(H, round(y1 * SS))):
        _span(y, left, right, color)


def ellipse(cx, cy, rx, ry, color, outline=INK, width=7):
    if outline is not None:
        ellipse(cx, cy, rx, ry, outline, None)
        if rx > width and ry > width:
            ellipse(cx, cy, rx - width, ry - width, color, None)
        return
    cx, cy, rx, ry = cx * SS, cy * SS, rx * SS, ry * SS
    if rx <= 0 or ry <= 0:
        return
    for y in range(max(0, math.ceil(cy - ry)), min(H, math.ceil(cy + ry))):
        dy = (y + 0.5 - cy) / ry
        half = rx * math.sqrt(max(0, 1 - dy * dy))
        _span(y, math.ceil(cx - half - 0.5), math.ceil(cx + half - 0.5), color)


def circle(cx, cy, r, color, outline=INK, width=7):
    ellipse(cx, cy, r, r, color, outline, width)


def line(x0, y0, x1, y1, color=INK, width=7):
    # All input geometry is in 1024-space; ellipse performs supersample scaling.
    length = math.hypot(x1 - x0, y1 - y0)
    steps = max(1, math.ceil(length * SS / max(1, width * SS / 4)))
    for i in range(steps + 1):
        t = i / steps
        circle(x0 + (x1 - x0) * t, y0 + (y1 - y0) * t,
               width / 2, color, None)


def rounded_rect(x0, y0, x1, y1, radius, color, outline=INK, width=7):
    if outline is not None:
        rounded_rect(x0, y0, x1, y1, radius, outline, None)
        rounded_rect(x0 + width, y0 + width, x1 - width, y1 - width,
                     max(0, radius - width), color, None)
        return
    radius = min(radius, (x1 - x0) / 2, (y1 - y0) / 2)
    rect(x0 + radius, y0, x1 - radius, y1, color)
    rect(x0, y0 + radius, x1, y1 - radius, color)
    for x in (x0 + radius, x1 - radius):
        for y in (y0 + radius, y1 - radius):
            circle(x, y, radius, color, None)


def polygon(points, color, outline=INK, width=7):
    pts = [(x * SS, y * SS) for x, y in points]
    for y in range(max(0, math.ceil(min(p[1] for p in pts))),
                   min(H, math.ceil(max(p[1] for p in pts)))):
        scan = y + 0.5
        cuts = []
        for i, (x0, y0) in enumerate(pts):
            x1, y1 = pts[(i + 1) % len(pts)]
            if (y0 <= scan < y1) or (y1 <= scan < y0):
                cuts.append(x0 + (scan - y0) * (x1 - x0) / (y1 - y0))
        cuts.sort()
        for j in range(0, len(cuts) - 1, 2):
            _span(y, math.ceil(cuts[j] - 0.5), math.ceil(cuts[j + 1] - 0.5), color)
    if outline is not None:
        for i, (x, y) in enumerate(points):
            xx, yy = points[(i + 1) % len(points)]
            line(x, y, xx, yy, outline, width)


def arc(cx, cy, rx, ry, start, end, color=INK, width=7):
    steps = max(2, math.ceil(abs(end - start) * max(rx, ry) * SS / 100))
    for i in range(steps + 1):
        a = math.radians(start + (end - start) * i / steps)
        circle(cx + rx * math.cos(a), cy + ry * math.sin(a), width / 2, color, None)


def ellipse_outline(cx, cy, rx, ry, color=INK, width=7):
    arc(cx, cy, rx, ry, 0, 360, color, width)


def bezier(p0, p1, p2, p3, steps=32):
    result = []
    for i in range(steps + 1):
        t = i / steps
        u = 1 - t
        result.append((u**3 * p0[0] + 3*u*u*t*p1[0] + 3*u*t*t*p2[0] + t**3*p3[0],
                       u**3 * p0[1] + 3*u*u*t*p1[1] + 3*u*t*t*p2[1] + t**3*p3[1]))
    return result


def path(start, *segments):
    points = [start]
    for a, b, end in segments:
        points.extend(bezier(points[-1], a, b, end)[1:])
    return points


def curve(start, *segments, color=INK, width=7):
    points = path(start, *segments)
    for a, b in zip(points, points[1:]):
        line(*a, *b, color, width)


def fluff_puff(cx, cy, r):
    # A continuous scalloped silhouette, a pooled cool crescent below, and
    # open contour strokes above: torn batting rather than separate snowballs.
    lobes = [(-.57, .14, .51), (-.25, -.29, .56), (.21, -.37, .53),
             (.59, .02, .47), (.32, .31, .48), (-.20, .35, .56)]
    edge = max(1.8, min(4.2, r * .12))
    for dx, dy, rr in lobes:
        circle(cx + dx*r, cy + dy*r, rr*r + edge, INK, None)
    for dx, dy, rr in lobes:
        circle(cx + dx*r, cy + dy*r, rr*r, FLUFF_SHADE, None)
    for dx, dy, rr in lobes[:4]:
        circle(cx + dx*r, cy + dy*r - .11*r, max(.5, rr*r - edge*.45), WHITE, None)
    ellipse(cx - .05*r, cy - .03*r, .64*r, .40*r, WHITE, None)
    arc(cx - .25*r, cy - .29*r, .53*r, .53*r, 205, 276, INK, max(1.5, edge*.7))
    arc(cx + .59*r, cy + .02*r, .45*r, .43*r, 292, 335, INK, max(1.5, edge*.7))


# Room: large unbroken warm areas keep the catastrophe legible at small sizes.
fill(WALL)
rect(0, 724, 1024, 1024, FLOOR)
rect(0, 717, 1024, 730, (160, 108, 69))
line(0, 718, 1024, 718, INK, 7)
for y in (815, 901, 985):
    line(0, y, 1024, y, (160, 107, 70), 3)
for x, y in ((110, 730), (788, 815), (275, 901)):
    line(x, y, x + 18, y + 85, (160, 107, 70), 3)
ellipse(512, 905, 430, 95, (178, 84, 62), INK, 7)
ellipse_outline(512, 902, 395, 71, (225, 140, 100), 5)
ellipse(514, 866, 365, 39, (143, 69, 53), None)

# The one crooked picture, rotated as a single composition.
def rotated(x, y):
    a = math.radians(-12)
    return (163 + x*math.cos(a) - y*math.sin(a),
            174 + x*math.sin(a) + y*math.cos(a))

polygon([rotated(x, y) for x, y in ((-78,-69),(78,-69),(78,69),(-78,69))],
        (199, 128, 67), INK, 7)
polygon([rotated(x, y) for x, y in ((-64,-55),(64,-55),(64,55),(-64,55))],
        LIGHT, INK, 5)
sx, sy = rotated(31, -27)
circle(sx, sy, 15, CREAM, INK, 3)
polygon([rotated(x,y) for x,y in ((-61,51),(-61,23),(-23,-7),(14,24),(35,10),(61,35),(61,51))],
        DEEP, INK, 3)

# Far-right floor lamp, tipped shade and trapped stuffing.
ellipse(935, 801, 45, 13, OCHRE, INK, 6)
line(936, 787, 936, 292, INK, 11)
line(934, 775, 934, 294, (190, 148, 85), 4)
polygon([(895,216),(965,203),(998,309),(857,324)], (228,175,92), INK, 7)
polygon([(906,225),(925,221),(906,307),(878,311)], CREAM, None)
line(861, 315, 995, 301, INK, 4)
line(969, 321, 969, 365, INK, 3)
circle(969, 369, 5, OCHRE, INK, 2)
fluff_puff(941, 200, 21)

# Sofa legs and upholstered main masses.
for x in (172, 805):
    polygon([(x,770),(x+40,770),(x+29,864),(x+3,864)], (98,64,46), INK, 7)
    line(x+8, 835, x+29, 835, (149,99,58), 4)
rounded_rect(95, 330, 930, 670, 69, TEAL, INK, 9)
rounded_rect(118, 352, 907, 629, 51, LIGHT, None)
rounded_rect(129, 366, 895, 641, 45, TEAL, None)
curve((176,397), ((310,377),(380,386),(460,397)), color=DEEP, width=4)
curve((594,396), ((696,381),(789,381),(846,398)), color=DEEP, width=4)
line(510, 369, 510, 598, DEEP, 5)
rounded_rect(150, 644, 875, 809, 34, DEEP, INK, 8)
rounded_rect(160, 716, 865, 795, 24, TEAL, None)
line(190, 782, 831, 782, LIGHT, 4)

# Two intact cushions bracket the visibly missing middle.
rounded_rect(172, 597, 356, 719, 27, LIGHT, INK, 7)
rounded_rect(180, 603, 353, 696, 22, TEAL, None)
curve((186,683), ((223,697),(301,699),(340,682)), color=DEEP, width=4)
circle(256, 645, 6, DEEP, None)
rounded_rect(686, 597, 860, 719, 27, LIGHT, INK, 7)
rounded_rect(693, 603, 854, 696, 22, TEAL, None)
curve((704,684), ((740,700),(802,697),(845,681)), color=DEEP, width=4)
circle(786, 644, 6, DEEP, None)

# Fat padded arms with restrained seam lines.
for x0, x1 in ((70,205),(820,955)):
    rounded_rect(x0, 474, x1, 794, 57, TEAL, INK, 8)
    rounded_rect(x0+11, 485, x1-11, 603, 45, LIGHT, None)
    curve((x0+24,600), ((x0+8,656),(x0+13,736),(x0+33,758)), color=DEEP, width=5)
    curve((x0+25,527), ((x0+38,505),(x1-32,505),(x1-20,530)), color=CREAM, width=3)

# Empty central cushion: a dark crater and outward-folded ripped upholstery.
ellipse(512, 690, 215, 70, (29, 48, 43), INK, 9)
polygon([(301,679),(242,612),(285,622),(265,567),(309,601),(300,556),
         (343,611),(359,594),(379,643),(388,665),(346,705)], TEAL)
polygon([(302,682),(259,628),(296,641),(281,590),(320,622),(312,580),
         (343,637),(360,618),(367,666),(343,690)], LIGHT, None)
line(273,581,292,608,CREAM,3)
line(307,572,328,610,CREAM,3)
polygon([(660,646),(702,579),(704,622),(739,563),(730,617),(784,590),
         (749,646),(774,634),(733,699),(685,719),(652,688)], TEAL)
polygon([(672,654),(695,603),(696,646),(730,588),(718,641),(766,609),
         (735,660),(751,654),(719,691),(686,701)], LIGHT, None)
line(731,580,719,612,CREAM,3)
line(774,603,750,631,CREAM,3)
polygon([(310,724),(355,704),(394,733),(431,713),(466,740),(502,720),
         (540,743),(579,714),(622,739),(676,708),(717,735),(749,813),
         (709,792),(722,856),(681,825),(659,871),(628,811),(590,872),
         (557,816),(522,882),(494,817),(450,872),(429,813),(393,863),
         (379,808),(331,852),(343,792),(302,818),(324,763)], TEAL)
polygon([(327,738),(355,720),(395,751),(432,732),(465,757),(503,739),
         (541,761),(580,734),(621,757),(674,727),(703,747),(726,787),
         (693,771),(702,818),(677,798),(658,832),(631,781),(591,835),
         (558,784),(523,842),(493,784),(451,833),(430,783),(395,828),
         (380,780),(351,815),(362,768),(325,789),(343,758)], LIGHT, None)
for a,b in (((336,750),(354,734)),((405,752),(429,741)),((477,759),(500,747)),
            ((554,761),(577,742)),((637,754),(671,737)),((332,807),(339,788)),
            ((449,846),(439,819)),((522,856),(514,830)),((655,844),(642,816))):
    line(*a,*b,CREAM,3)

# Exposed springs, conspicuous silhouettes against the dark gap and white drift.
def spring(cx, bottom, lean):
    points = [(cx,bottom),(cx-8,bottom-18),(cx+18+lean*.2,bottom-29),
              (cx-18+lean*.35,bottom-44),(cx+19+lean*.5,bottom-60),
              (cx-17+lean*.65,bottom-77),(cx+18+lean*.8,bottom-92),
              (cx-10+lean,bottom-108)]
    for a,b in zip(points,points[1:]):
        line(*a,*b,INK,10)
    for a,b in zip(points,points[1:]):
        line(*a,*b,(177,186,181),5)
    ellipse(cx+lean-1,bottom-111,19,7,(177,186,181),INK,4)

# Torn cover slumped over the right arm, with an unmistakably dangling zipper.
polygon([(854,585),(898,605),(931,654),(941,725),(918,765),(898,736),
         (881,756),(865,719),(849,734),(844,675),(821,636)], DEEP, INK, 7)
polygon([(856,601),(883,618),(912,667),(918,718),(899,703),(885,725),
         (870,696),(858,702),(858,658),(838,636)], LIGHT, None)
curve((872,625), ((903,666),(883,719),(902,781)), color=INK, width=12)
curve((872,625), ((903,666),(883,719),(902,781)), color=(189,174,136), width=6)
for i in range(10):
    y=656+i*11
    x=890 if i<6 else 890+(i-5)*1.6
    line(x-5,y,x+5,y-1,INK,2)
ellipse(906,786,7,12,(198,156,82),INK,3)
ellipse(906,786,2,5,DEEP,None)

# Rear stuffing piles; irregular lobe sizes preserve the burst, not a white band.
for x,y,r in ((296,703,39),(330,660,39),(376,678,46),(405,620,38),
              (456,656,48),(520,640,45),(583,650,47),(636,660,45),
              (682,690,41),(728,715,31),(303,754,34),(349,750,46),
              (404,731,45),(467,741,45),(531,743,49),(597,735,44),(661,749,42)):
    fluff_puff(x,y,r)
spring(317, 705, -18)
spring(725, 705, 12)

# Tail extends right and curls upward above the drift.
polygon(path((621,692),
             ((671,680),(707,741),(754,711)),
             ((791,693),(797,645),(777,621)),
             ((820,631),(836,682),(811,721)),
             ((794,755),(741,783),(682,764)),
             ((650,755),(631,727),(621,692))), GOLD, INK, 8)
polygon(path((781,630),
             ((812,642),(819,669),(812,692)),
             ((800,704),(782,704),(771,699)),
             ((789,676),(791,653),(781,630))), CREAM, INK, 5)
curve((689,731), ((722,758),(764,748),(786,730)), color=OCHRE, width=7)
arc(797,670,49,57,286,344,INK,5)
arc(802,669,65,72,283,341,INK,4)

# Hind paws splayed, half-buried: the posture is proud and absurdly comfortable.
ellipse(385,741,75,45,OCHRE,INK,8)
ellipse(650,741,72,44,OCHRE,INK,8)
ellipse(359,754,55,33,CREAM,INK,6)
ellipse(670,754,55,33,CREAM,INK,6)
for x in (340,358,668,685):
    curve((x,752), ((x-4,762),(x-3,767),(x+1,772)), width=3)

# Broad chest-out torso, deliberately a single large golden silhouette.
ellipse(512,560,165,185,GOLD,INK,9)
polygon(path((372,517), ((347,565),(354,635),(395,681)),
             ((379,630),(382,578),(395,548))), OCHRE, None)
polygon(path((615,480), ((676,540),(678,637),(623,695)),
             ((652,619),(639,553),(615,480))), OCHRE, None)
# Cream bib is pointed and furry, not a geometric white oval.
polygon(path((454,444), ((478,467),(545,466),(574,439)),
             ((612,477),(613,529),(598,573)),
             ((583,606),(563,618),(546,644))) +
        [(531,623),(515,658),(499,628),(478,642),(475,615),(451,623),(452,594)] +
        path((452,594), ((417,553),(418,486),(454,444)))[1:], CREAM, INK, 5)
curve((463,506), ((476,523),(481,525),(488,523)), color=(222,181,123), width=4)
curve((557,522), ((569,520),(576,507),(579,501)), color=(222,181,123), width=4)

# Straight front legs and neatly paired large cream paws.
polygon(path((419,577), ((408,634),(414,714),(418,768)),
             ((421,796),(483,800),(489,769)),
             ((491,715),(489,650),(480,605))), GOLD, INK, 7)
polygon(path((548,602), ((538,655),(539,726),(542,771)),
             ((547,797),(607,797),(612,767)),
             ((612,711),(617,641),(602,580))), GOLD, INK, 7)
curve((426,639), ((426,689),(430,719),(429,749)), color=OCHRE, width=8)
curve((602,636), ((598,690),(597,719),(599,749)), color=OCHRE, width=8)
ellipse(454,781,46,34,CREAM,INK,7)
ellipse(574,781,46,34,CREAM,INK,7)
for x in (440,461,560,581):
    curve((x,782), ((x-3,790),(x-2,797),(x,802)), width=3.5)

# Collar, gold tag and head. The collar follows the lifted chin.
polygon(path((406,425), ((449,449),(571,450),(619,422)),
             ((617,447),(611,460),(598,468)),
             ((548,488),(454,484),(420,462)),
             ((414,452),(408,440),(406,425))), (185,57,45), INK, 7)
curve((427,443), ((472,462),(564,465),(604,443)), color=(235,93,60), width=5)
circle(516,474,7,(224,173,68),INK,3)
circle(516,497,21,(244,192,70),INK,5)
arc(515,497,12,12,190,280,CREAM,3)

# Long floppy ears with a flowing outline, behind the large head.
polygon(path((410,255), ((364,240),(333,299),(332,367)),
             ((330,417),(326,483),(352,507)),
             ((377,531),(408,496),(410,459)),
             ((417,400),(437,309),(410,255))), OCHRE, INK, 8)
polygon(path((614,255), ((661,239),(692,299),(692,369)),
             ((694,423),(702,482),(676,506)),
             ((650,531),(622,500),(617,461)),
             ((609,400),(586,306),(614,255))), OCHRE, INK, 8)
curve((370,309), ((342,370),(373,408),(351,461)),
      ((345,480),(358,490),(367,484)), color=(154,92,42), width=5)
curve((657,311), ((680,365),(649,409),(674,461)),
      ((680,478),(669,490),(660,486)), color=(154,92,42), width=5)
ellipse(512,330,150,135,GOLD,INK,8)
# Small crown tufts are integrated with the silhouette.
polygon([(463,210),(473,183),(489,204),(506,180),(520,200),(538,184),(550,211)], GOLD, INK,6)
ellipse(510,237,59,28,GOLD,None)
# Warm face planes, without visual noise.
ellipse(382,367,16,42,OCHRE,None)
ellipse(643,367,16,41,OCHRE,None)
ellipse(513,395,105,66,CREAM,INK,5)
ellipse(464,387,53,34,CREAM,None)
ellipse(558,387,53,34,CREAM,None)
ellipse(409,379,24,13,(231,142,105),None)
ellipse(614,379,24,13,(231,142,105),None)

# Half-lidded sideways glance: broad ivory crescents, pupils tucked far left.
left_eye = path((414,326), ((431,336),(464,338),(483,324)),
                ((479,353),(432,359),(414,326)))
right_eye = path((538,325), ((555,334),(589,332),(609,315)),
                 ((607,348),(560,354),(538,325)))
polygon(left_eye,CREAM,INK,4)
polygon(right_eye,CREAM,INK,4)
ellipse(436,338,9,10,INK,None)
ellipse(558,335,9,10,INK,None)
circle(433,335,2.2,WHITE,None)
circle(555,332,2.2,WHITE,None)
# Heavy lids make the dog unshakeably calm; eyebrows are markedly asymmetrical.
curve((413,325), ((434,336),(461,338),(483,324)), width=12)
curve((538,324), ((558,335),(589,331),(609,315)), width=12)
curve((415,299), ((432,288),(457,290),(471,295)), width=7)
curve((548,289), ((562,275),(585,272),(601,278)), width=11)
# Broad charcoal nose, highlight, philtrum, and deliberately lopsided closed smile.
polygon(path((474,369), ((484,353),(523,352),(536,367)),
             ((544,380),(526,396),(511,399)),
             ((495,398),(471,382),(474,369))), INK, INK, 4)
ellipse(500,366,14,4,(121,94,69),None)
curve((511,397), ((510,404),(511,410),(514,415)), width=5)
curve((456,408), ((484,432),(547,435),(574,399)), width=6)
curve((568,399), ((573,396),(580,397),(584,401)), width=4)
curve((455,405), ((449,404),(446,407),(446,412)), width=3)
for x,y in ((452,388),(466,396),(558,386),(570,379)):
    circle(x,y,2,INK,None)

# The incriminating evidence: a little stuffing hat, ear tuft and nose tuft.
fluff_puff(511,186,35)
fluff_puff(348,448,19)
fluff_puff(484,368,13)
for x,y,r in ((474,543,9),(542,571,8),(493,587,5),(432,761,7),(591,772,8)):
    fluff_puff(x,y,r)

# Foreground drift exposes the front flap between the clumps.
for x,y,r in ((111,582,25),(899,563,25),(238,789,26),(286,815,34),
              (344,803,31),(380,832,38),(470,836,31),(536,824,28),
              (618,830,37),(690,812,40),(741,835,28),
              (345,875,33),(408,898,41),(481,908,50),(559,913,41),(616,894,31),
              (197,905,20),(764,931,21),(849,860,18)):
    fluff_puff(x,y,r)

# Eighteen airborne tufts, enlarged for clarity at thumbnail size.
for x,y,r in ((69,352,24),(263,318,17),(307,139,20),(409,97,14),
              (651,109,24),(749,221,30),(832,91,16),(861,395,22),
              (970,440,16),(65,668,16),(234,468,29),(772,473,20),
              (134,87,13),(969,117,14),(67,231,19),(201,390,21),
              (751,337,23),(810,550,19)):
    fluff_puff(x,y,r)
for cx,cy,rx,ry,a,b in ((260,311,29,22,217,273),(758,216,38,30,285,338),
                        (236,462,36,34,155,213),(856,389,31,27,260,313)):
    arc(cx,cy,rx,ry,a,b,INK,3)

# Loose ripped threads, entirely wordless storytelling.
curve((285,726), ((269,728),(278,742),(263,751)), color=CREAM, width=3)
curve((747,740), ((762,747),(749,765),(768,770)), color=CREAM, width=3)

# Exact 2x2 box downsample, using integer arithmetic for reproducibility.
pixels = bytearray(SIZE * SIZE * 3)
for y in range(SIZE):
    row0 = (2*y) * W * 3
    row1 = row0 + W * 3
    dst = y * SIZE * 3
    for x in range(SIZE):
        a = row0 + 6*x
        b = row1 + 6*x
        d = dst + 3*x
        for c in range(3):
            pixels[d+c] = (canvas[a+c] + canvas[a+3+c] +
                           canvas[b+c] + canvas[b+3+c] + 2) // 4


def chunk(kind, data):
    return (struct.pack('>I', len(data)) + kind + data +
            struct.pack('>I', binascii.crc32(kind + data) & 0xffffffff))


scanlines = bytearray()
for y in range(SIZE):
    scanlines.append(0)
    scanlines.extend(pixels[y*SIZE*3:(y+1)*SIZE*3])
png = (b'\x89PNG\r\n\x1a\n' +
       chunk(b'IHDR', struct.pack('>IIBBBBB', SIZE, SIZE, 8, 2, 0, 0, 0)) +
       chunk(b'IDAT', zlib.compress(bytes(scanlines), 9)) +
       chunk(b'IEND', b''))
output_dir = os.environ.get('MAKEFUN_OUTPUT_DIR', '/output')
os.makedirs(output_dir, exist_ok=True)
output_path = os.path.join(output_dir, 'entry.png')
with open(output_path, 'wb') as output:
    output.write(png)
os.chmod(output_path, 0o644)
print(len(png))
