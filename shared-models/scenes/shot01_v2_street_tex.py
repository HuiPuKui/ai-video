"""Generate crisp high-contrast Chinese commercial street signboard textures (horizontal + vertical side-signs)."""
from pathlib import Path
from PIL import Image, ImageDraw, ImageFont

OUT_DIR = Path(__file__).resolve().parent.parent / 'frames' / 'textures_shot01_v2' / 'street'
OUT_DIR.mkdir(parents=True, exist_ok=True)
FONT_PATH = '/System/Library/Fonts/Hiragino Sans GB.ttc'


def get_font(size):
    return ImageFont.truetype(FONT_PATH, size=int(size), index=2)


def make_h_sign(filename, bg, border, title, sub, fg1='#FFFFFF', fg2='#FEF08A', accent=None, w=960, h=320):
    img = Image.new('RGB', (w, h), bg)
    dr = ImageDraw.Draw(img)
    dr.rounded_rectangle((10, 10, w - 10, h - 10), radius=28, fill=bg, outline=border, width=12)
    if accent:
        dr.rounded_rectangle((28, 26, w - 28, int(h * 0.58)), radius=18, fill=accent)
    dr.text((w // 2, int(h * 0.37)), title, font=get_font(int(h * 0.30)), fill=fg1, anchor='mm')
    dr.text((w // 2, int(h * 0.77)), sub, font=get_font(int(h * 0.16)), fill=fg2, anchor='mm')
    img.save(OUT_DIR / filename)


def make_v_sign(filename, bg, border, chars, fg='#FFFFFF', badge_bg=None, badge_txt=None, w=260, h=760):
    """Protruding vertical Asian commercial street side-signboard (super iconic depth!)."""
    img = Image.new('RGB', (w, h), bg)
    dr = ImageDraw.Draw(img)
    dr.rounded_rectangle((8, 8, w - 8, h - 8), radius=24, fill=bg, outline=border, width=10)
    y_start = 95
    if badge_bg and badge_txt:
        dr.rounded_rectangle((28, 28, w - 28, 120), radius=16, fill=badge_bg)
        dr.text((w // 2, 74), badge_txt, font=get_font(44), fill='#FFFFFF', anchor='mm')
        y_start = 185
    n = len(chars)
    span = h - y_start - 55
    step = span / max(1, n)
    fsz = min(108, int(step * 0.78))
    f = get_font(fsz)
    for i, ch in enumerate(chars):
        cy = int(y_start + step * (i + 0.45))
        dr.text((w // 2, cy), ch, font=f, fill=fg, anchor='mm')
    img.save(OUT_DIR / filename)


def main():
    # Grand Pedestrian Street Archway
    make_h_sign(
        'arch_main.png', '#1E3A8A', '#38BDF8',
        '大学商业街 · 步行区', 'CAMPUS WALKING STREET · 美食 · 潮玩 · 便利店',
        fg1='#FFFFFF', fg2='#BAE6FD', accent='#0284C7', w=1280, h=300,
    )

    # 8 Distinct Shop Facade Signboards (4 Left + 4 Right)
    make_h_sign('shop_milktea.png', '#F43F5E', '#FFF1F2', '冰酒奶茶铺', '黑糖珍珠 · 鲜果茶 · 第二杯半价', '#FFFFFF', '#FFE4E6', '#E11D48')
    make_h_sign('shop_24h.png', '#0284C7', '#E0F2FE', '24H 校园便利店', '零食 · 冷饮 · 关东煮 · 充电宝', '#FFFFFF', '#FEF08A', '#0369A1')
    make_h_sign('shop_blindbox.png', '#7C3AED', '#F5D0FE', '欧气盲盒潮玩屋', '限量隐藏款 1/144 · 抽盒机', '#FFFFFF', '#FDE047', '#6D28D9')
    make_h_sign('shop_bakery.png', '#D97706', '#FEF3C7', '元气手作烘焙坊', '现烤菠萝包 · 草莓奶油蛋糕', '#FFFFFF', '#FEF9C3', '#B45309')
    make_h_sign('shop_ramen.png', '#B91C1C', '#FDE68A', '深夜豚骨拉面', '浓郁汤底 · 温泉蛋 · 免费加面', '#FEF9C3', '#FDE047', '#991B1B')
    make_h_sign('shop_cafe.png', '#0F766E', '#CCFBF1', '慢时光自习咖啡', '手冲拿铁 · 冰美式 · Wi-Fi', '#FFFFFF', '#99F6E4', '#115E59')
    make_h_sign('shop_snack.png', '#EA580C', '#FFEDD5', '脆皮炸鸡小吃站', '现炸鸡排 · 章鱼小丸子 · 烤冷面', '#FFFFFF', '#FEF08A', '#C2410C')
    make_h_sign('shop_book.png', '#2563EB', '#DBEAFE', '次元文创书店', '手账 · 漫画 · 周边 · 拍立得', '#FFFFFF', '#BFDBFE', '#1D4ED8')

    # Protruding Vertical Hanging Light-Box Signs (gives rich Asian shopping street silhouette!)
    make_v_sign('vsign_milktea.png', '#FB7185', '#FFFFFF', '珍珠奶茶', '#FFFFFF', '#BE123C', 'HOT')
    make_v_sign('vsign_24h.png', '#0EA5E9', '#FFFFFF', '便利超市', '#FFFFFF', '#F59E0B', '24H')
    make_v_sign('vsign_blindbox.png', '#8B5CF6', '#FDE047', '盲盒潮玩', '#FEF08A', '#EC4899', 'NEW')
    make_v_sign('vsign_bakery.png', '#F59E0B', '#FFFBEB', '手作烘焙', '#FFFFFF', '#92400E', '现烤')
    make_v_sign('vsign_ramen.png', '#DC2626', '#FDE047', '豚骨拉面', '#FEF9C3', '#111827', '名店')
    make_v_sign('vsign_cafe.png', '#14B8A6', '#FFFFFF', '精品咖啡', '#FFFFFF', '#0F172A', 'CAFE')
    make_v_sign('vsign_snack.png', '#F97316', '#FFFFFF', '炸鸡小吃', '#FFFFFF', '#DC2626', '超香')
    make_v_sign('vsign_lottery.png', '#EF4444', '#FACC15', '好运刮乐', '#FEF08A', '#B91C1C', '头奖')

    # Blind-Box Machine Header & Scratch-Card Poster
    make_h_sign('prop_blindbox.png', '#EC4899', '#FDE047', '欧气盲盒机', '隐藏款 1/144 · 扫码开抽', '#FFFFFF', '#FEF08A', '#DB2777', w=640, h=260)
    make_h_sign('prop_scratch.png', '#DC2626', '#FACC15', '幸运刮刮乐', '最高头奖 100 万 · 现刮现兑', '#FEF08A', '#FFFFFF', '#B91C1C', w=640, h=260)

    print(f'Generated {len(list(OUT_DIR.glob("*.png")))} street signboard textures in {OUT_DIR}')


if __name__ == '__main__':
    main()
