"""비니stock 앱 아이콘 만들기 (2026-12-12). 외부 그림(icons8) 대신 직접 그린 아이콘을 icons/ 에 저장.
다시 만들 때만 실행: py -3 scripts/make_icons.py (Pillow 필요). 빌드(generate_web.py)는 icons/ 폴더를 dist 로 복사만 함."""
from pathlib import Path
from PIL import Image, ImageDraw

ROOT = Path(__file__).resolve().parent.parent
BG, GRID, UP, LINE = (11, 15, 25), (30, 41, 59), (52, 211, 153), (250, 204, 21)  # 대시보드 색 (상승 = 초록)


def draw(size, rounded=True):
    s = 4  # 크게 그린 뒤 줄여서 가장자리를 부드럽게
    W = size * s
    im = Image.new('RGBA', (W, W), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    if rounded:
        d.rounded_rectangle([0, 0, W - 1, W - 1], radius=int(W * 0.22), fill=BG)
    else:
        d.rectangle([0, 0, W, W], fill=BG)
    for k in (0.35, 0.55, 0.75):  # 옅은 가로줄
        d.line([(W * 0.14, W * k), (W * 0.86, W * k)], fill=GRID, width=max(1, W // 120))
    # 캔들 4개: 아래에서 위로 오르는 모양 (마지막만 큼)
    cs = [(0.24, 0.62, 0.78, 0.56, 0.82, UP), (0.40, 0.52, 0.66, 0.46, 0.70, UP),
          (0.56, 0.42, 0.58, 0.36, 0.62, UP), (0.72, 0.22, 0.48, 0.16, 0.52, UP)]
    bw = W * 0.10
    for x, top, bot, hi, lo, col in cs:
        cx = W * x
        d.line([(cx, W * hi), (cx, W * lo)], fill=col, width=max(2, W // 70))
        d.rounded_rectangle([cx - bw / 2, W * top, cx + bw / 2, W * bot], radius=W * 0.015, fill=col)
    # 상승 추세선
    pts = [(W * 0.18, W * 0.80), (W * 0.40, W * 0.62), (W * 0.56, W * 0.50), (W * 0.84, W * 0.20)]
    d.line(pts, fill=LINE, width=max(3, W // 45), joint='curve')
    return im.resize((size, size), Image.LANCZOS)


def main():
    out = ROOT / 'icons'
    out.mkdir(exist_ok=True)
    draw(192).save(out / 'icon-192.png')
    draw(512).save(out / 'icon-512.png')
    draw(180, rounded=False).convert('RGB').save(out / 'apple-touch-icon.png')  # 아이폰은 투명 대신 검게 채우므로 꽉 찬 사각형
    print('saved', sorted(p.name for p in out.glob('*.png')))


if __name__ == '__main__':
    main()
