"""Extract and pack calibrated puppet parts from repository sources; originals stay intact.

Run with Pillow, NumPy, SciPy and Inkscape available. The two artist prompts explain
where the generated back wall came from and the unsuccessful gold portrait request.
"""
from pathlib import Path
import hashlib
import json
import re
import subprocess
import tempfile

import numpy as np
from PIL import Image, ImageDraw, ImageFilter
from scipy import ndimage

OUT = Path(__file__).resolve().parent
ROOT = OUT.parents[2]
REC = ROOT / "assets/recovered-20261127"
GEN = ROOT / "assets/generated-20261127"


def points(s):
    return [tuple(map(int, pair.split(','))) for pair in s.split()]


def mask_source(image, white, remove_white_holes=True):
    """Remove the connected white studio matte while retaining enclosed highlights."""
    a = np.array(image.convert('RGB'), dtype=float)
    if not white:
        return image.convert('RGBA')
    light = np.min(a, axis=2)
    components, n = ndimage.label(light > 235)
    background = np.unique(np.r_[components[0], components[-1], components[:, 0], components[:, -1]])
    bright = ndimage.sum(light > 251, components, range(n + 1))
    keep = np.flatnonzero(bright > 300) if remove_white_holes else []
    matte = np.isin(components, np.union1d(background[background != 0], np.asarray(keep, dtype=int)[np.asarray(keep, dtype=int) != 0]))
    near_edge = ndimage.binary_dilation(matte)
    alpha = np.ones_like(light)
    alpha[near_edge] = np.clip((252 - light[near_edge]) / 22, 0, 1)
    alpha[matte & (light < 235)] = 1
    # Unmix the white edge of the JPEG against its known white backing.
    rgb = np.clip((a - (1 - alpha[:, :, None]) * 255) / np.maximum(alpha[:, :, None], .001), 0, 255)
    return Image.fromarray(np.dstack([rgb, alpha * 255]).astype('uint8'))


def extract(image, outline):
    p = points(outline) if isinstance(outline, str) else outline
    # Supersample the polygon only over its bounding box.
    xs, ys = zip(*p)
    box = (max(0, min(xs)-1), max(0, min(ys)-1), min(image.width, max(xs)+2), min(image.height, max(ys)+2))
    result = image.crop(box)
    w, h = result.size
    m = Image.new('L', (w*3, h*3))
    ImageDraw.Draw(m).polygon([((x-box[0])*3,(y-box[1])*3) for x,y in p], fill=255)
    alpha = np.array(m.resize((w,h),Image.Resampling.LANCZOS),dtype='uint16') * np.array(result.getchannel('A'),dtype='uint16') // 255
    result.putalpha(Image.fromarray(alpha.astype('uint8')))
    return result, [box[0],box[1]]


def mirror(shape, center):
    return [(center-x,y) for x,y in points(shape)]


# Coordinates are in each original's own pixels, with no edits to the source.
NEXUS = {
    'torso':'407,303 459,291 498,303 547,291 609,306 681,330 684,357 659,390 672,457 660,557 628,653 593,674 578,712 584,763 640,777 698,820 750,919 737,1017 588,1017 541,921 481,922 424,1034 278,1034 258,922 294,852 363,823 405,774 429,696 404,661 370,644 343,558 330,440 347,387 324,354 319,335',
    'leftUpper':'339,330 388,330 352,375 336,404 319,452 300,519 298,556 272,639 272,668 231,675 213,655 222,568 239,506 240,452 251,409 267,378 289,349',
    'leftFore':'226,642 266,649 289,677 305,732 330,784 326,807 300,830 281,822 243,786 202,741 194,695 198,660',
    'leftPalm':'290,794 315,784 338,796 371,818 393,829 408,849 391,865 379,855 365,857 349,870 332,875 307,866 290,849 284,829',
    'leftFingers':'298,846 312,845 328,855 350,884 346,893 337,895 318,870 310,875 300,862 297,852 314,848 332,835 348,840 357,849 369,874 384,897 382,911 371,913 354,887 346,864 336,860 341,852 347,834 364,831 378,845 387,867 403,903 401,918 392,920 385,912 374,881 367,856 357,850 365,840 376,830 390,830 405,849 412,869 419,899 417,907 407,909 401,897 396,871 386,852',
}
# The sphere's rods, upper suspension and antenna are fixed to its shell.
ATLAS = {
    'torso':'329,22 348,19 434,195 473,163 487,144 517,118 571,110 630,110 674,135 681,156 734,193 766,234 782,315 805,429 809,449 788,455 777,503 749,555 728,594 703,647 715,677 771,675 840,692 853,752 812,782 747,782 674,767 629,766 557,754 494,765 447,779 354,779 310,754 320,696 383,668 453,671 453,643 416,573 382,539 359,493 339,454 334,426 347,315 371,258 401,213',
    'leftUpper':'330,152 353,155 373,178 389,215 401,259 396,296 374,342 366,413 365,451 333,454 335,399 344,330 351,294 348,245 333,237 297,287 342,277 353,295 348,314 278,330 270,373 250,441 223,495 208,539 178,560 140,556 135,523 148,476 167,450 183,440 179,416 194,366 208,336 215,301 231,259 260,224 279,229 310,182 314,168',
    'leftFore':'153,512 176,505 205,510 231,525 260,541 306,551 347,574 371,583 389,587 399,600 394,628 367,649 337,636 316,618 268,607 214,592 164,576 144,561 137,540',
    'leftPalm':'350,595 375,585 403,593 438,606 465,627 470,650 435,665 416,679 391,671 359,650 341,638',
    'leftFingers':'391,657 404,646 420,647 442,703 446,722 440,734 431,733 415,708 404,681 397,667 412,658 428,639 444,638 453,651 464,686 470,723 473,751 467,766 455,768 451,748 451,721 444,693 434,669 428,653 442,641 457,632 475,637 482,651 495,683 500,716 499,743 494,752 484,755 479,747 480,718 473,686 463,655',
}
ATLAS.update({
    'rightFore':'950,515 978,508 1005,518 1017,540 1014,561 991,585 946,601 902,616 866,633 838,646 808,647 791,633 784,612 786,592 808,576 841,560 881,543 925,534',
    'rightPalm':'792,588 810,585 831,597 842,614 843,636 829,649 808,654 786,660 765,674 743,691 717,699 687,689 665,678 670,651 704,631 736,622 765,608',
    'rightFingers':'653,680 668,666 685,674 686,695 674,724 669,749 676,776 670,790 657,798 647,792 640,770 639,733 642,705 651,683 667,686 674,679 686,672 699,677 707,689 699,714 691,739 690,763 687,781 678,788 668,780 667,759 669,725 680,691 693,683 708,675 720,680 730,688 724,710 716,732 713,759 705,768 695,765 692,749 695,722 706,694',
})
AUREUS = {
    'torso':'236,215 252,213 310,213 333,218 341,235 394,248 405,252 397,294 395,341 381,377 375,454 363,475 359,508 369,531 375,600 371,635 347,658 342,720 179,720 151,675 145,615 147,583 157,578 165,523 170,504 170,472 160,450 161,395 163,350 151,330 148,284 153,240 182,235 231,226',
    'head':'280,16 290,19 303,31 320,35 334,49 345,71 350,99 351,111 355,111 352,136 342,158 341,184 336,197 332,196 330,179 321,189 313,202 311,218 254,218 252,205 248,189 240,180 240,198 233,195 229,175 224,151 218,136 215,114 219,108 218,86 222,65 232,46 252,28 266,23',
    'leftUpper':'155,239 151,267 151,303 162,334 143,347 128,359 112,391 107,421 100,443 86,449 48,432 36,427 47,401 60,368 76,332 94,303 102,276 126,252',
    'leftFore':'42,410 56,407 86,424 105,440 104,458 98,500 94,546 91,578 83,590 44,595 35,589 37,560 36,518 35,468 31,447',
    'leftPalm':'40,584 60,579 88,582 98,599 109,615 123,632 136,646 143,674 137,686 127,681 115,657 98,650 91,664 79,671 43,673 39,656',
    'leftFingers':'43,646 55,643 61,651 63,675 66,690 74,709 71,720 62,720 51,703 45,684 41,665 48,656 59,639 69,639 79,668 81,690 93,717 98,732 92,738 79,728 65,711 62,690 58,665 65,650 77,636 85,641 90,656 96,683 105,704 119,720 122,734 114,738 102,727 86,708 78,687 75,665 81,649 90,637 100,640 103,656 110,682 124,705 132,718 127,731 119,732 102,713 91,687 86,660',
    'rightUpper':'403,254 425,258 447,274 463,294 464,310 476,342 490,386 503,425 504,448 488,457 456,457 435,442 425,427 418,391 409,367 399,350 391,330',
    'rightFore':'437,427 461,425 498,432 515,448 506,455 499,487 482,540 470,590 460,604 446,616 405,604 404,589 414,550 420,510 418,474',
    'rightPalm':'405,595 420,598 453,603 456,620 449,643 438,671 432,699 415,705 394,698 377,687 359,670 341,683 332,696 324,698 328,681 347,654 367,636 387,624',
    'rightFingers':'370,661 389,669 389,691 373,730 358,749 350,753 349,744 357,722 366,704 373,679 384,673 398,679 398,699 389,734 377,764 365,767 362,755 377,714 382,689 395,675 408,681 409,704 399,737 389,772 378,777 375,766 382,740 395,695 405,682 419,682 431,690 428,713 414,754 405,771 396,774 394,765 401,745 412,705',
}

geometry = {
    'nexus':{'scale':.54,'seat':[501,910],'hinge':[500,682],'neck':[504,302], 'left':[[310,376],[249,662],[309,804],[365,863]],'right':[[698,376],[759,662],[699,804],[643,863]]},
    'atlas':{'scale':.52,'seat':[568,723],'hinge':[570,610],'neck':[571,362], 'left':[[345,190],[174,540],[363,615],[437,681]],'right':[[809,201],[971,536],[816,621],[707,692]]},
    'aureus':{'scale':.81,'seat':[274,570],'hinge':[268,485],'neck':[283,216], 'left':[[130,283],[69,438],[66,584],[82,662]],'right':[[423,294],[468,448],[429,607],[397,690]]},
}


def make_sheet(name,parts,origins):
    row_width=1536
    sheet=Image.new('RGBA',(row_width,3000))
    x=y=row_h=0
    sprites={}
    for key,im in parts.items():
        if x+im.width+4>row_width: x,y,row_h=0,y+row_h+4,0
        sheet.paste(im,(x,y))
        sprites[key]=[x,y,im.width,im.height,*origins[key]]
        x+=im.width+4;row_h=max(row_h,im.height)
    sheet.crop((0,0,row_width,y+row_h)).save(OUT/(name+'-parts.png'),optimize=True)
    return {'width':row_width,'height':y+row_h,'sprites':sprites}


def gaze_patches(face, key):
    # Warp source iris texture inside each eyelid. Each expression retains its
    # exact eyelids, brows, cheeks and mouth. A small strip keeps the atlas lean.
    eye_y = {'neutral':112,'focused':113,'curious':106,'happy':112,
             'concerned':112,'sleepy':115,'wake':108}[key]
    ry = {'focused':4.6,'sleepy':3.1,'curious':7.1,'wake':7.2}.get(key,5.7)
    x0, y0, w, h = 24, eye_y-12, 134, 26
    patch = np.asarray(face.crop((x0,y0,x0+w,y0+h)))
    ys, xs = np.indices((h,w), dtype=float)
    field = np.zeros_like(xs)
    for eye_x in (47,133):
        radius = ((xs+x0-eye_x)/18)**2 + ((ys+y0-eye_y)/ry)**2
        field = np.maximum(field, np.clip(1-radius,0,1))
    for direction,(dx,dy) in {'left':(-4,0),'right':(4,0),'up':(0,-1.8),'down':(0,1.8)}.items():
        coords=np.stack([ys-dy*field,xs-dx*field])
        channels=[ndimage.map_coordinates(patch[:,:,i],coords,order=1,mode='nearest') for i in range(4)]
        yield key+'-'+direction,Image.fromarray(np.stack(channels,axis=2)),[413+x0,11+y0]


def character(name,path,paths,symmetric=None):
    raw=Image.open(path).convert('RGBA')
    source=mask_source(raw,name!='aureus')
    parts={};origins={}
    for key,outline in paths.items():
        parts[key],origins[key]=extract(source,outline)
        if symmetric and key.startswith('left'):
            right='right'+key[4:]
            parts[right],origins[right]=extract(source,mirror(outline,symmetric))
    if name=='nexus':
        sheet=Image.open(GEN/'nexus-front-expression-study-v1.png')
        cells=['neutral','focused','curious','happy','concerned','sleepy','wake','blink']
        for i,key in enumerate(cells):
            x0=round(i%4*sheet.width/4);x1=round((i%4+1)*sheet.width/4)
            y0=round(i//4*sheet.height/2);y1=round((i//4+1)*sheet.height/2)
            face=mask_source(sheet.crop((x0,y0,x1,y1)),True,False)
            bbox=face.getchannel('A').point(lambda a:255 if a>100 else 0).getbbox()
            face=face.crop(bbox)
            # Use each entire coordinated source face, normalized onto one neck mount.
            parts[key]=face.resize((182,292),Image.Resampling.LANCZOS)
            origins[key]=[413,11]
            if key != 'blink':
                for patch_name,patch,origin in gaze_patches(parts[key],key):
                    parts[patch_name],origins[patch_name]=patch,origin
        angles={'left':'viewer-left-neutral-v1','right':'viewer-right-neutral-v2','working':'down-working-v1','thinking':'down-thinking-hard-v1'}
        for key,file in angles.items():
            face=Image.open(GEN/('nexus-head-'+file+'.png')).convert('RGBA')
            alpha=np.array(face.getchannel('A'))
            ys,xs=np.nonzero(alpha>=128)
            box=(xs.min()-1,ys.min()-1,xs.max()+2,ys.max()+2)
            face=face.crop(box)
            w=round(face.width*292/face.height)
            parts[key]=face.resize((w,292),Image.Resampling.LANCZOS)
            origins[key]=[504-w//2,11]
        portrait=parts['neutral'].crop((0,0,182,220))
    elif name=='atlas':
        optic=source.crop((523,313,620,410))
        m=Image.new('L',optic.size)
        ImageDraw.Draw(m).ellipse((2,1,94,93),fill=255)
        optic.putalpha(m.filter(ImageFilter.GaussianBlur(.55)))
        parts['optic']=optic;origins['optic']=[523,313]
        portrait=source.crop((312,96,831,578))
    else:
        portrait=parts['head'].copy()
    portrait.thumbnail((122,125),Image.Resampling.LANCZOS)
    canvas=Image.new('RGBA',(144,144));canvas.paste(portrait,((144-portrait.width)//2,(144-portrait.height)//2))
    canvas.save(OUT/(name+'-portrait.png'),optimize=True)
    return {**geometry[name],'source':str(path.relative_to(ROOT)),'atlas':make_sheet(name,parts,origins)}


def svg_mask(paths,rects=()):
    with tempfile.TemporaryDirectory() as tmp:
        svg=Path(tmp)/'mask.svg';png=Path(tmp)/'mask.png'
        markup=''.join('<path fill="white" d="'+p+'"/>' for p in paths)
        for x,y,w,h,r in rects:
            markup+=f'<rect x="{x}" y="{y}" width="{w}" height="{h}" rx="{r}" fill="white"/>'
        svg.write_text('<svg xmlns="http://www.w3.org/2000/svg" width="1536" height="865">'+markup+'</svg>')
        subprocess.run(['inkscape',str(svg),'--export-filename='+str(png)],check=True,stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL)
        return Image.open(png).convert('RGBA').getchannel('A').copy()


def room():
    scene=(ROOT/'prototype/scene.js').read_text()
    def array(const):
        block=re.search(r'const '+const+r' = \[(.*?)\];',scene,re.S).group(1)
        return re.findall(r"'(M[^']+)'",block)
    desk=re.search(r"const DESK_PATH = '([^']+)'",scene).group(1)
    source=Image.open(REC/'bright-room-intake-role-panels.jpeg').convert('RGB')
    background=Image.open(OUT/'study-generated.png').resize((1536,865),Image.Resampling.LANCZOS)
    # Move the center of the rear window above the shared seat.
    wall=Image.new('RGB',(1536,865))
    wall.paste(background,(0,-122))
    glass=svg_mask(array('GLASS_SHELLS'))
    source_array=np.array(source).astype(float)
    luma=source_array@np.array([.2126,.7152,.0722])
    # The original window through the glass is replaced by the new room. Retain
    # photographed caustics and real tube edges at the original exact coordinates.
    base=ndimage.gaussian_filter(luma,5)
    spec=np.clip((luma-base)/65,0,1)
    shadow=np.clip((base-luma)/95,0,.58)
    wall_array=np.asarray(wall).astype(float)
    reflection=wall_array*.68+np.array([48,57,59])
    reflection=reflection*(1-shadow[:,:,None])
    reflection=reflection+(244-reflection)*spec[:,:,None]
    wall.paste(Image.fromarray(np.uint8(np.clip(reflection,0,255))),mask=glass)
    common=svg_mask([desk,*array('RIM_PATHS')],[(347,17,220,94,9),(969,17,220,94,9)])
    wall.paste(source,mask=common)
    wall.save(OUT/'study-registered.png',optimize=True)
    return {'source':'assets/recovered-20261127/bright-room-intake-role-panels.jpeg','generated':'study-generated.png','registered':'study-registered.png','fixedGeometry':'Scene desk, glass-shell and rim paths. Hard brass rings, signs, both terminals and the foreground use source pixels. Transparent glass reflects the new backdrop. Shared chair is mounted live.', 'width':1536,'height':865}


if __name__=='__main__':
    registrations={
        'nexus':character('nexus',REC/'nexus-seated-candidate.jpeg',NEXUS,1008),
        'atlas':character('atlas',REC/'atlas-seated-candidate.jpeg',ATLAS,1147),
        'aureus':character('aureus',ROOT/'references/robot-aureus-reference.png',AUREUS),
    }
    record={'format':1,'units':'source pixels; each sprite is [atlas x,y,width,height, original x,y]','characters':registrations,'room':room(),'provenance':{}}
    for path in sorted(OUT.glob('*.png')):
        record['provenance'][path.name]={'bytes':path.stat().st_size,'sha256':hashlib.sha256(path.read_bytes()).hexdigest()}
    (ROOT/'prototype/cast-registration.json').write_text(json.dumps(record,indent=2)+'\n')
