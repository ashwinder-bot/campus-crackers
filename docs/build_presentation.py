#!/usr/bin/env python3
"""Build the Campus Crackers presentation slides (PPTX → PDF)."""

import math
from pathlib import Path
from pptx import Presentation
from pptx.util import Inches, Pt, Emu
from pptx.dml.color import RGBColor
from pptx.enum.text import PP_ALIGN, MSO_ANCHOR
from pptx.enum.shapes import MSO_SHAPE
from PIL import Image, ImageDraw, ImageFont

HERE = Path(__file__).resolve().parent
OUT = HERE / "pdf"
OUT.mkdir(exist_ok=True)
IMG_DIR = HERE / "presentation_images"
IMG_DIR.mkdir(exist_ok=True)

# ── Colour palette ──
DARK_NAVY   = RGBColor(0x0F, 0x1B, 0x3D)
BRAND_BLUE  = RGBColor(0x25, 0x63, 0xEB)
LIGHT_BG    = RGBColor(0xF6, 0xF7, 0xFB)
WHITE       = RGBColor(0xFF, 0xFF, 0xFF)
AMBER       = RGBColor(0xF5, 0x9E, 0x0B)
GREEN       = RGBColor(0x16, 0xA3, 0x4A)
RED_ACCENT  = RGBColor(0xDC, 0x26, 0x26)
PURPLE      = RGBColor(0x7C, 0x3A, 0xED)
TEAL        = RGBColor(0x0D, 0x94, 0x88)
GRAY        = RGBColor(0x64, 0x74, 0x8B)
LIGHT_BLUE  = RGBColor(0xDB, 0xEA, 0xFE)
LIGHT_GREEN = RGBColor(0xDC, 0xFC, 0xE7)
LIGHT_AMBER = RGBColor(0xFE, 0xF3, 0xC7)
LIGHT_PURPLE= RGBColor(0xED, 0xE9, 0xFE)

prs = Presentation()
prs.slide_width = Inches(13.333)
prs.slide_height = Inches(7.5)


# ── Helper functions ──

def add_bg(slide, color=LIGHT_BG):
    """Fill slide background."""
    bg = slide.background
    fill = bg.fill
    fill.solid()
    fill.fore_color.rgb = color


def add_shape(slide, left, top, width, height, fill_color, corner_radius=Inches(0.15)):
    """Add a rounded rectangle."""
    shape = slide.shapes.add_shape(MSO_SHAPE.ROUNDED_RECTANGLE, left, top, width, height)
    shape.fill.solid()
    shape.fill.fore_color.rgb = fill_color
    shape.line.fill.background()
    shape.shadow.inherit = False
    # Set corner radius
    if hasattr(shape, 'adjustments') and len(shape.adjustments) > 0:
        try:
            shape.adjustments[0] = corner_radius / min(width, height) if min(width, height) > 0 else 0.1
        except Exception:
            pass
    return shape


def add_text_box(slide, left, top, width, height, text, font_size=18,
                 bold=False, color=DARK_NAVY, alignment=PP_ALIGN.LEFT,
                 font_name="Calibri"):
    """Add a text box."""
    txBox = slide.shapes.add_textbox(left, top, width, height)
    tf = txBox.text_frame
    tf.word_wrap = True
    p = tf.paragraphs[0]
    p.text = text
    p.font.size = Pt(font_size)
    p.font.bold = bold
    p.font.color.rgb = color
    p.font.name = font_name
    p.alignment = alignment
    return txBox


def add_multi_text(slide, left, top, width, height, lines, default_size=16,
                   default_color=DARK_NAVY, line_spacing=1.3):
    """Add multi-line text. lines = [(text, size, bold, color), ...]"""
    txBox = slide.shapes.add_textbox(left, top, width, height)
    tf = txBox.text_frame
    tf.word_wrap = True
    for i, line_data in enumerate(lines):
        text = line_data[0]
        size = line_data[1] if len(line_data) > 1 else default_size
        bold = line_data[2] if len(line_data) > 2 else False
        color = line_data[3] if len(line_data) > 3 else default_color
        align = line_data[4] if len(line_data) > 4 else PP_ALIGN.LEFT

        if i == 0:
            p = tf.paragraphs[0]
        else:
            p = tf.add_paragraph()
        p.text = text
        p.font.size = Pt(size)
        p.font.bold = bold
        p.font.color.rgb = color
        p.font.name = "Calibri"
        p.alignment = align
        p.space_after = Pt(size * 0.5)
    return txBox


def add_icon_card(slide, left, top, width, height, icon_text, title, desc,
                  bg_color=WHITE, icon_color=BRAND_BLUE, title_color=DARK_NAVY):
    """Add a card with an icon, title, and description."""
    card = add_shape(slide, left, top, width, height, bg_color)

    # Icon circle
    icon_size = Inches(0.6)
    icon_shape = slide.shapes.add_shape(
        MSO_SHAPE.OVAL, left + Inches(0.3), top + Inches(0.3),
        icon_size, icon_size
    )
    icon_shape.fill.solid()
    icon_shape.fill.fore_color.rgb = icon_color
    icon_shape.line.fill.background()
    tf = icon_shape.text_frame
    tf.paragraphs[0].text = icon_text
    tf.paragraphs[0].font.size = Pt(20)
    tf.paragraphs[0].font.color.rgb = WHITE
    tf.paragraphs[0].alignment = PP_ALIGN.CENTER

    # Title
    add_text_box(slide, left + Inches(0.3), top + Inches(1.1), width - Inches(0.6),
                 Inches(0.4), title, font_size=16, bold=True, color=title_color)

    # Description
    add_text_box(slide, left + Inches(0.3), top + Inches(1.5), width - Inches(0.6),
                 height - Inches(1.8), desc, font_size=12, color=GRAY)


def add_accent_line(slide, left, top, width, color=BRAND_BLUE):
    """Add a horizontal accent line."""
    line = slide.shapes.add_shape(MSO_SHAPE.RECTANGLE, left, top, width, Pt(4))
    line.fill.solid()
    line.fill.fore_color.rgb = color
    line.line.fill.background()


# ── Generate architecture diagram image ──

def make_arch_diagram():
    """Create architecture diagram as PNG."""
    img = Image.new('RGB', (1800, 900), '#F6F7FB')
    draw = ImageDraw.Draw(img)
    try:
        font_title = ImageFont.truetype("/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf", 22)
        font = ImageFont.truetype("/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf", 16)
        font_sm = ImageFont.truetype("/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf", 13)
    except Exception:
        font_title = font = font_sm = ImageFont.load_default()

    boxes = [
        (60,  80,  280, 160, '#DBEAFE', 'Next.js Frontend',   'Chat · KB · Admin · Settings'),
        (360, 80,  580, 160, '#E0E7FF', 'FastAPI Backend',     'REST API · Validation'),
        (660, 80,  880, 160, '#FEF3C7', 'Query Classifier',    'Topic · Injection · Scope'),
        (960, 80, 1180, 160, '#DCFCE7', 'Retriever',           'Rewrite · Embed · Threshold'),
        (1280, 80, 1500, 160, '#F3E8FF', 'ChromaDB',           'Vector Store (cosine)'),
        (660, 260, 880, 340, '#FEF3C7', 'Relevance Gate',      'Above threshold?'),
        (360, 420, 580, 500, '#FEE2E2', 'Fixed Refusal',       '+ Department pointer'),
        (960, 420, 1180, 500, '#DCFCE7', 'LLM Generation',     'Prompt v0 / v1 / v2'),
        (660, 560, 880, 640, '#E0E7FF', 'Code Validator',      'Citations · Numbers'),
        (1280, 420, 1500, 500, '#F3E8FF', 'SQLite DB',         'Chats · Docs · Feedback'),
        (60,  420, 280, 500, '#DBEAFE', 'Ingestion Pipeline',  'Web · PDF · DOCX · TXT'),
        (60,  260, 280, 340, '#E0E7FF', 'Gemini Embeddings',   'gemini-embedding-001'),
    ]

    for x1, y1, x2, y2, color, title, sub in boxes:
        # Shadow
        draw.rounded_rectangle([x1+3, y1+3, x2+3, y2+3], radius=12, fill='#D5DAEA')
        # Box
        draw.rounded_rectangle([x1, y1, x2, y2], radius=12, fill=color, outline='#0F1B3D', width=2)
        draw.text(((x1+x2)//2, y1+28), title, fill='#0F1B3D', font=font, anchor='mm')
        draw.text(((x1+x2)//2, y1+54), sub, fill='#64748B', font=font_sm, anchor='mm')

    # Arrows
    arrows = [
        (280, 120, 360, 120), (580, 120, 660, 120), (880, 120, 960, 120),
        (1180, 120, 1280, 120),  # Retriever → ChromaDB
        (1070, 160, 1070, 260),  # Retriever down
        (1070, 260, 880, 300),   # to gate
        (660, 300, 580, 460),    # gate → refusal (no)
        (880, 300, 960, 460),    # gate → LLM (yes)
        (1070, 500, 880, 600),   # LLM → Validator
        (660, 600, 580, 180),    # Validator → API (loop back)
        (170, 500, 170, 340),    # Ingestion → Embeddings
        (280, 300, 1280, 300),   # Embeddings → ChromaDB (long)
        (1180, 460, 1280, 460),  # LLM → SQLite
    ]
    for x1, y1, x2, y2 in arrows:
        draw.line([(x1, y1), (x2, y2)], fill='#0F1B3D', width=2)
        # Arrowhead
        angle = math.atan2(y2-y1, x2-x1)
        ax = x2 - 12 * math.cos(angle - 0.4)
        ay = y2 - 12 * math.sin(angle - 0.4)
        bx = x2 - 12 * math.cos(angle + 0.4)
        by = y2 - 12 * math.sin(angle + 0.4)
        draw.polygon([(x2, y2), (int(ax), int(ay)), (int(bx), int(by))], fill='#0F1B3D')

    # Labels near gate
    draw.text((620, 345), "No", fill='#DC2626', font=font, anchor='mm')
    draw.text((920, 345), "Yes", fill='#16A34A', font=font, anchor='mm')

    path = IMG_DIR / "architecture.png"
    img.save(str(path), quality=95)
    return path


def make_tech_stack_image():
    """Create tech stack visual."""
    img = Image.new('RGB', (1600, 500), '#F6F7FB')
    draw = ImageDraw.Draw(img)
    try:
        font_title = ImageFont.truetype("/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf", 20)
        font = ImageFont.truetype("/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf", 15)
    except Exception:
        font_title = font = ImageFont.load_default()

    stacks = [
        (50,  40, 350, 460, '#DBEAFE', '#2563EB', 'Frontend', [
            'Next.js 16 (App Router)', 'TypeScript', 'Tailwind CSS 4',
            'Lucide Icons', 'react-markdown', 'Vitest + Testing Library'
        ]),
        (420, 40, 720, 460, '#E0E7FF', '#4F46E5', 'Backend', [
            'Python 3.14', 'FastAPI', 'Pydantic v2',
            'SQLAlchemy 2', 'SQLite', 'pytest (95 tests)'
        ]),
        (790, 40, 1090, 460, '#DCFCE7', '#16A34A', 'AI / RAG', [
            'Gemini 3.1 Flash-Lite', 'gemini-embedding-001',
            'ChromaDB (cosine)', 'LangChain (splitting only)',
            'Custom RAG pipeline', '3 prompt versions'
        ]),
        (1160, 40, 1540, 460, '#F3E8FF', '#7C3AED', 'DevOps', [
            'Docker (single container)', 'docker-compose',
            'Render blueprint', 'Offline demo mode',
            'CI: lint + typecheck', '120 total tests'
        ]),
    ]

    for x1, y1, x2, y2, bg, accent, title, items in stacks:
        draw.rounded_rectangle([x1, y1, x2, y2], radius=16, fill=bg, outline=accent, width=2)
        draw.rounded_rectangle([x1, y1, x2, y1+50], radius=16, fill=accent)
        draw.rectangle([x1, y1+35, x2, y1+50], fill=accent)  # bottom corners of header
        draw.text(((x1+x2)//2, y1+25), title, fill='white', font=font_title, anchor='mm')
        for i, item in enumerate(items):
            draw.text((x1+25, y1+70 + i*55), f"• {item}", fill='#0F1B3D', font=font)

    path = IMG_DIR / "tech_stack.png"
    img.save(str(path), quality=95)
    return path


def make_contribution_pie():
    """Create contribution pie chart."""
    img = Image.new('RGB', (1200, 700), '#F6F7FB')
    draw = ImageDraw.Draw(img)
    try:
        font_title = ImageFont.truetype("/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf", 22)
        font = ImageFont.truetype("/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf", 15)
        font_sm = ImageFont.truetype("/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf", 13)
    except Exception:
        font_title = font = font_sm = ImageFont.load_default()

    colors = ['#2563EB', '#16A34A', '#F59E0B', '#7C3AED', '#0D9488', '#DC2626']
    labels = [
        'Prompt Design\n& Iteration Log',
        'Document Ingestion\n& Knowledge Base',
        'Retrieval & Safety\nGates',
        'Backend API &\nAdmin',
        'Frontend UI\n& Reel',
        'Testing, Eval\n& Documentation',
    ]
    percentages = [16.67] * 6  # Equal contribution

    # Draw pie
    cx, cy, r = 350, 350, 250
    start = -90
    for i, (pct, color) in enumerate(zip(percentages, colors)):
        extent = pct / 100 * 360
        draw.pieslice([cx-r, cy-r, cx+r, cy+r], start, start+extent, fill=color, outline='white', width=3)
        # Label angle
        mid_angle = math.radians(start + extent/2)
        lx = cx + (r * 0.65) * math.cos(mid_angle)
        ly = cy + (r * 0.65) * math.sin(mid_angle)
        draw.text((int(lx), int(ly)), f"{pct:.0f}%", fill='white', font=font, anchor='mm')
        start += extent

    # Legend
    for i, (label, color) in enumerate(zip(labels, colors)):
        y = 100 + i * 90
        draw.rectangle([700, y, 730, y+30], fill=color)
        lines = label.split('\n')
        for j, line in enumerate(lines):
            draw.text((745, y + j*22 + 5), line, fill='#0F1B3D', font=font)

    path = IMG_DIR / "contributions_pie.png"
    img.save(str(path), quality=95)
    return path


def make_test_results_image():
    """Create test results visual."""
    img = Image.new('RGB', (1400, 500), '#F6F7FB')
    draw = ImageDraw.Draw(img)
    try:
        font_title = ImageFont.truetype("/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf", 24)
        font_big = ImageFont.truetype("/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf", 48)
        font = ImageFont.truetype("/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf", 16)
        font_sm = ImageFont.truetype("/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf", 13)
    except Exception:
        font_title = font_big = font = font_sm = ImageFont.load_default()

    # Cards
    cards = [
        (50, 50, 320, 450, '#DCFCE7', '#16A34A', '95', 'Backend Tests', 'Python pytest\nAll passing ✓'),
        (370, 50, 640, 450, '#DBEAFE', '#2563EB', '25', 'Frontend Tests', 'Vitest + RTL\nAll passing ✓'),
        (690, 50, 960, 450, '#FEF3C7', '#F59E0B', '21/23', 'Integration Tests', 'Test table\n91% pass rate'),
        (1010, 50, 1350, 450, '#F3E8FF', '#7C3AED', '120', 'Total Tests', 'Full coverage of\npipeline + safety'),
    ]

    for x1, y1, x2, y2, bg, accent, number, title, desc in cards:
        draw.rounded_rectangle([x1, y1, x2, y2], radius=16, fill=bg, outline=accent, width=2)
        draw.text(((x1+x2)//2, y1+120), number, fill=accent, font=font_big, anchor='mm')
        draw.text(((x1+x2)//2, y1+200), title, fill='#0F1B3D', font=font_title, anchor='mm')
        for j, line in enumerate(desc.split('\n')):
            draw.text(((x1+x2)//2, y1+270 + j*30), line, fill='#64748B', font=font, anchor='mm')

    path = IMG_DIR / "test_results.png"
    img.save(str(path), quality=95)
    return path


def make_rag_flow_image():
    """Create RAG pipeline flow diagram."""
    img = Image.new('RGB', (1800, 500), '#F6F7FB')
    draw = ImageDraw.Draw(img)
    try:
        font_title = ImageFont.truetype("/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf", 18)
        font = ImageFont.truetype("/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf", 14)
        font_sm = ImageFont.truetype("/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf", 12)
    except Exception:
        font_title = font = font_sm = ImageFont.load_default()

    steps = [
        (30,  150, 240, 350, '#DBEAFE', '1. Question', 'Student asks\na question'),
        (280, 150, 490, 350, '#FEF3C7', '2. Classify', 'Topic detection\n+ injection check'),
        (530, 150, 740, 350, '#E0E7FF', '3. Retrieve', 'Embed → ChromaDB\n→ top-k chunks'),
        (780, 150, 990, 350, '#FEF3C7', '4. Threshold', 'Relevant chunks\nabove 0.35?'),
        (1030,150, 1240,350, '#DCFCE7', '5. Generate', 'LLM with prompt\n(v0 / v1 / v2)'),
        (1280,150, 1490,350, '#FEE2E2', '6. Validate', 'Citation IDs +\nnumber check'),
        (1530,150, 1740,350, '#DBEAFE', '7. Respond', 'Answer with\ncitations'),
    ]

    for x1, y1, x2, y2, bg, title, desc in steps:
        draw.rounded_rectangle([x1, y1, x2, y2], radius=14, fill=bg, outline='#0F1B3D', width=2)
        draw.text(((x1+x2)//2, y1+45), title, fill='#0F1B3D', font=font_title, anchor='mm')
        for j, line in enumerate(desc.split('\n')):
            draw.text(((x1+x2)//2, y1+100 + j*25), line, fill='#64748B', font=font, anchor='mm')

    # Arrows between steps
    for i in range(len(steps) - 1):
        x1 = steps[i][2]
        x2 = steps[i+1][0]
        y = 250
        draw.line([(x1+5, y), (x2-5, y)], fill='#0F1B3D', width=3)
        # arrowhead
        draw.polygon([(x2-5, y), (x2-15, y-8), (x2-15, y+8)], fill='#0F1B3D')

    # Refusal path from threshold
    draw.line([(885, 350), (885, 430), (200, 430), (200, 390)], fill='#DC2626', width=2)
    draw.text((540, 440), "No relevant chunks → Fixed refusal (no model call)", fill='#DC2626', font=font, anchor='mm')

    path = IMG_DIR / "rag_flow.png"
    img.save(str(path), quality=95)
    return path


# ── Generate all images ──
print("Generating images...")
arch_img = make_arch_diagram()
tech_img = make_tech_stack_image()
pie_img = make_contribution_pie()
test_img = make_test_results_image()
rag_img = make_rag_flow_image()
print("Images generated.")


# ══════════════════════════════════════════════════════════════════════════════
# SLIDE 1: Title Slide
# ══════════════════════════════════════════════════════════════════════════════
slide = prs.slides.add_slide(prs.slide_layouts[6])  # Blank
add_bg(slide, DARK_NAVY)

# Accent bar
add_shape(slide, Inches(0), Inches(0), Inches(13.333), Pt(6), BRAND_BLUE)

# Title
add_text_box(slide, Inches(1), Inches(1.5), Inches(11), Inches(1.2),
             "CAMPUS CRACKERS", font_size=52, bold=True, color=WHITE)
add_text_box(slide, Inches(1), Inches(2.8), Inches(11), Inches(0.8),
             "AI-Powered Bennett University Helpdesk (RAG)", font_size=28, color=LIGHT_BLUE)

# Subtitle
add_text_box(slide, Inches(1), Inches(4.0), Inches(11), Inches(0.6),
             "Prompt Engineering / Generative AI Course Project — SCSE4041", font_size=18, color=GRAY)

# Accent line
add_accent_line(slide, Inches(1), Inches(5.0), Inches(3), BRAND_BLUE)

# Team info
add_text_box(slide, Inches(1), Inches(5.3), Inches(5), Inches(0.4),
             "Team Leader: Ashwinder Singh", font_size=18, bold=True, color=WHITE)
add_text_box(slide, Inches(1), Inches(5.8), Inches(5), Inches(0.4),
             "Team Size: 6 Members  •  November 2026", font_size=16, color=GRAY)

# Right side feature highlights
features = ["RAG Pipeline", "3 Prompt Versions", "120 Tests", "Docker Deployment"]
for i, feat in enumerate(features):
    add_shape(slide, Inches(8.5), Inches(4.5 + i*0.6), Inches(3.5), Inches(0.45), RGBColor(0x1E, 0x29, 0x4D))
    add_text_box(slide, Inches(8.7), Inches(4.52 + i*0.6), Inches(3.3), Inches(0.4),
                 f"✦  {feat}", font_size=14, color=LIGHT_BLUE)


# ══════════════════════════════════════════════════════════════════════════════
# SLIDE 2: Problem Statement
# ══════════════════════════════════════════════════════════════════════════════
slide = prs.slides.add_slide(prs.slide_layouts[6])
add_bg(slide, LIGHT_BG)

add_text_box(slide, Inches(0.8), Inches(0.4), Inches(5), Inches(0.6),
             "THE PROBLEM", font_size=14, bold=True, color=BRAND_BLUE)
add_text_box(slide, Inches(0.8), Inches(0.8), Inches(11), Inches(0.8),
             "Why Bennett University Needs a Smart Helpdesk", font_size=36, bold=True, color=DARK_NAVY)
add_accent_line(slide, Inches(0.8), Inches(1.6), Inches(2.5), BRAND_BLUE)

# Problem cards
problems = [
    ("📄", "Scattered Information",
     "Exam rules, fees, hostel policies, attendance requirements spread across webpages & PDFs",
     LIGHT_BLUE, BRAND_BLUE),
    ("🔍", "Multiple Sources",
     "Students must search several pages or contact multiple offices for a single answer",
     LIGHT_AMBER, AMBER),
    ("⚠️", "Dangerous Hallucinations",
     "A generic chatbot can invent a fee, date, or rule — costing students real money or an exam",
     RGBColor(0xFE, 0xE2, 0xE2), RED_ACCENT),
    ("🎯", "Need: Grounded Answers",
     "Answers must come ONLY from official documents, with citations, refusing when unsure",
     LIGHT_GREEN, GREEN),
]

for i, (icon, title, desc, bg, accent) in enumerate(problems):
    col = i % 2
    row = i // 2
    left = Inches(0.8 + col * 6.0)
    top = Inches(2.2 + row * 2.4)

    card = add_shape(slide, left, top, Inches(5.5), Inches(2.0), bg)
    add_accent_line(slide, left, top, Inches(5.5), accent)

    add_text_box(slide, left + Inches(0.3), top + Inches(0.3), Inches(4.8), Inches(0.4),
                 f"{icon}  {title}", font_size=22, bold=True, color=DARK_NAVY)
    add_text_box(slide, left + Inches(0.3), top + Inches(0.9), Inches(4.8), Inches(1.0),
                 desc, font_size=16, color=GRAY)


# ══════════════════════════════════════════════════════════════════════════════
# SLIDE 3: Our Solution
# ══════════════════════════════════════════════════════════════════════════════
slide = prs.slides.add_slide(prs.slide_layouts[6])
add_bg(slide, LIGHT_BG)

add_text_box(slide, Inches(0.8), Inches(0.4), Inches(5), Inches(0.6),
             "OUR SOLUTION", font_size=14, bold=True, color=BRAND_BLUE)
add_text_box(slide, Inches(0.8), Inches(0.8), Inches(11), Inches(0.8),
             "RAG-Based Helpdesk with Safety Gates", font_size=36, bold=True, color=DARK_NAVY)
add_accent_line(slide, Inches(0.8), Inches(1.6), Inches(2.5), BRAND_BLUE)

steps = [
    ("1", "Ingest & Embed", "Official pages and PDFs → cleaned, chunked, embedded into ChromaDB", BRAND_BLUE),
    ("2", "Classify & Retrieve", "Question classified, rewritten if follow-up, matched against chunks", GREEN),
    ("3", "Threshold Gate", "Only if relevant chunks clear similarity threshold → call the LLM", AMBER),
    ("4", "Code Validation", "Citations must map to retrieved chunks; every number must appear in sources", PURPLE),
]

for i, (num, title, desc, color) in enumerate(steps):
    left = Inches(0.8 + i * 3.1)
    top = Inches(2.2)

    # Number circle
    circle = slide.shapes.add_shape(MSO_SHAPE.OVAL, left + Inches(1.0), top, Inches(0.7), Inches(0.7))
    circle.fill.solid()
    circle.fill.fore_color.rgb = color
    circle.line.fill.background()
    tf = circle.text_frame
    tf.paragraphs[0].text = num
    tf.paragraphs[0].font.size = Pt(28)
    tf.paragraphs[0].font.bold = True
    tf.paragraphs[0].font.color.rgb = WHITE
    tf.paragraphs[0].alignment = PP_ALIGN.CENTER

    add_text_box(slide, left, top + Inches(1.0), Inches(2.8), Inches(0.4),
                 title, font_size=20, bold=True, color=DARK_NAVY, alignment=PP_ALIGN.CENTER)
    add_text_box(slide, left, top + Inches(1.5), Inches(2.8), Inches(1.0),
                 desc, font_size=14, color=GRAY, alignment=PP_ALIGN.CENTER)

# Key differentiator box
add_shape(slide, Inches(0.8), Inches(5.2), Inches(11.5), Inches(1.5), RGBColor(0xEF, 0xF6, 0xFF))
add_text_box(slide, Inches(1.2), Inches(5.4), Inches(10.5), Inches(0.4),
             "🛡️ KEY DIFFERENTIATOR: Safety-First Design", font_size=20, bold=True, color=BRAND_BLUE)
add_text_box(slide, Inches(1.2), Inches(5.9), Inches(10.5), Inches(0.6),
             "If the documents don't contain the answer → the system says so instead of guessing. "
             "Prompt injections blocked before model is called. Numbers verified against source text.",
             font_size=15, color=DARK_NAVY)


# ══════════════════════════════════════════════════════════════════════════════
# SLIDE 4: Architecture Diagram
# ══════════════════════════════════════════════════════════════════════════════
slide = prs.slides.add_slide(prs.slide_layouts[6])
add_bg(slide, LIGHT_BG)

add_text_box(slide, Inches(0.8), Inches(0.3), Inches(5), Inches(0.5),
             "ARCHITECTURE", font_size=14, bold=True, color=BRAND_BLUE)
add_text_box(slide, Inches(0.8), Inches(0.7), Inches(11), Inches(0.7),
             "System Architecture — End-to-End Flow", font_size=32, bold=True, color=DARK_NAVY)
add_accent_line(slide, Inches(0.8), Inches(1.3), Inches(2.5), BRAND_BLUE)

slide.shapes.add_picture(str(arch_img), Inches(0.5), Inches(1.6), Inches(12.3), Inches(5.6))


# ══════════════════════════════════════════════════════════════════════════════
# SLIDE 5: RAG Pipeline Flow
# ══════════════════════════════════════════════════════════════════════════════
slide = prs.slides.add_slide(prs.slide_layouts[6])
add_bg(slide, LIGHT_BG)

add_text_box(slide, Inches(0.8), Inches(0.3), Inches(5), Inches(0.5),
             "RAG PIPELINE", font_size=14, bold=True, color=BRAND_BLUE)
add_text_box(slide, Inches(0.8), Inches(0.7), Inches(11), Inches(0.7),
             "7-Step RAG Pipeline with Safety Gates", font_size=32, bold=True, color=DARK_NAVY)
add_accent_line(slide, Inches(0.8), Inches(1.3), Inches(2.5), BRAND_BLUE)

slide.shapes.add_picture(str(rag_img), Inches(0.3), Inches(1.8), Inches(12.7), Inches(3.5))

# Safety features bar at bottom
safety_items = [
    ("🚫", "Injection Blocking", "Regex + heuristic detection"),
    ("📊", "Relevance Threshold", "Cosine similarity gate (0.35)"),
    ("✅", "Citation Validation", "IDs must map to retrieved chunks"),
    ("🔢", "Number Grounding", "Every number verified in source"),
]
for i, (icon, title, desc) in enumerate(safety_items):
    left = Inches(0.5 + i * 3.2)
    top = Inches(5.6)
    add_shape(slide, left, top, Inches(2.9), Inches(1.3), WHITE)
    add_text_box(slide, left + Inches(0.2), top + Inches(0.15), Inches(2.5), Inches(0.4),
                 f"{icon} {title}", font_size=15, bold=True, color=DARK_NAVY)
    add_text_box(slide, left + Inches(0.2), top + Inches(0.6), Inches(2.5), Inches(0.5),
                 desc, font_size=12, color=GRAY)


# ══════════════════════════════════════════════════════════════════════════════
# SLIDE 6: Technology Stack
# ══════════════════════════════════════════════════════════════════════════════
slide = prs.slides.add_slide(prs.slide_layouts[6])
add_bg(slide, LIGHT_BG)

add_text_box(slide, Inches(0.8), Inches(0.3), Inches(5), Inches(0.5),
             "TECHNOLOGY", font_size=14, bold=True, color=BRAND_BLUE)
add_text_box(slide, Inches(0.8), Inches(0.7), Inches(11), Inches(0.7),
             "Technology Stack", font_size=32, bold=True, color=DARK_NAVY)
add_accent_line(slide, Inches(0.8), Inches(1.3), Inches(2.5), BRAND_BLUE)

slide.shapes.add_picture(str(tech_img), Inches(0.5), Inches(1.8), Inches(12.3), Inches(3.8))

# Code stats
add_shape(slide, Inches(0.8), Inches(5.9), Inches(11.5), Inches(1.2), WHITE)
stats_text = "📐 Backend: 1,843 lines (Python)  •  Frontend: 1,270 lines (TypeScript)  •  Evaluation: 1,369 lines  •  Tests: 940 lines  •  Total: ~5,400+ lines of code"
add_text_box(slide, Inches(1.2), Inches(6.1), Inches(10.8), Inches(0.4),
             stats_text, font_size=16, bold=True, color=DARK_NAVY, alignment=PP_ALIGN.CENTER)
add_text_box(slide, Inches(1.2), Inches(6.5), Inches(10.8), Inches(0.4),
             "Development assistant: Claude Code (Claude Sonnet 5.5)  •  AI tool: Google Gemini API (gemini-3.1-flash-lite + gemini-embedding-001); OpenAI also supported",
             font_size=13, color=GRAY, alignment=PP_ALIGN.CENTER)


# ══════════════════════════════════════════════════════════════════════════════
# SLIDE 7: Prompt Design & Iteration
# ══════════════════════════════════════════════════════════════════════════════
slide = prs.slides.add_slide(prs.slide_layouts[6])
add_bg(slide, LIGHT_BG)

add_text_box(slide, Inches(0.8), Inches(0.3), Inches(5), Inches(0.5),
             "PROMPT ENGINEERING", font_size=14, bold=True, color=BRAND_BLUE)
add_text_box(slide, Inches(0.8), Inches(0.7), Inches(11), Inches(0.7),
             "3 Prompt Versions — Iterative Improvement", font_size=32, bold=True, color=DARK_NAVY)
add_accent_line(slide, Inches(0.8), Inches(1.3), Inches(2.5), BRAND_BLUE)

# Three prompt version cards
versions = [
    ("V0", "Baseline", "Course brief prompt, verbatim", [
        "10 strict rules",
        "4-part answer format",
        "No machine-checkable markers",
        "Frozen as experiment control",
    ], GRAY, RGBColor(0xF1, 0xF5, 0xF9)),
    ("V1", "Structured", "Machine-checkable citations", [
        "[S#] citation protocol",
        "\"Copy numbers verbatim\"",
        "Exact refusal wording",
        "Partial-answer & conflict rules",
    ], BRAND_BLUE, LIGHT_BLUE),
    ("V2", "Advanced (Final)", "JSON output + grounding checklist", [
        "Classified topic passed in",
        "Silent grounding checklist",
        "Strict JSON output",
        "Explicit decision rules",
    ], GREEN, LIGHT_GREEN),
]

for i, (ver, name, desc, features, accent, bg) in enumerate(versions):
    left = Inches(0.8 + i * 4.1)
    top = Inches(1.8)
    w = Inches(3.8)
    h = Inches(5.2)

    card = add_shape(slide, left, top, w, h, bg)
    add_accent_line(slide, left, top, w, accent)

    # Version badge
    badge = add_shape(slide, left + Inches(0.3), top + Inches(0.3), Inches(0.7), Inches(0.5), accent)
    tf = badge.text_frame
    tf.paragraphs[0].text = ver
    tf.paragraphs[0].font.size = Pt(16)
    tf.paragraphs[0].font.bold = True
    tf.paragraphs[0].font.color.rgb = WHITE
    tf.paragraphs[0].alignment = PP_ALIGN.CENTER

    add_text_box(slide, left + Inches(1.2), top + Inches(0.35), Inches(2.3), Inches(0.4),
                 name, font_size=20, bold=True, color=DARK_NAVY)
    add_text_box(slide, left + Inches(0.3), top + Inches(1.0), Inches(3.2), Inches(0.4),
                 desc, font_size=14, color=GRAY)

    # Feature list
    for j, feat in enumerate(features):
        add_text_box(slide, left + Inches(0.3), top + Inches(1.6 + j * 0.7), Inches(3.2), Inches(0.6),
                     f"→  {feat}", font_size=14, color=DARK_NAVY)

    # Arrow between cards
    if i < 2:
        arrow_left = left + w + Inches(0.1)
        arrow = slide.shapes.add_shape(MSO_SHAPE.RIGHT_ARROW, arrow_left, top + Inches(2.4),
                                       Inches(0.3), Inches(0.4))
        arrow.fill.solid()
        arrow.fill.fore_color.rgb = accent
        arrow.line.fill.background()


# ══════════════════════════════════════════════════════════════════════════════
# SLIDE 8: Test Results
# ══════════════════════════════════════════════════════════════════════════════
slide = prs.slides.add_slide(prs.slide_layouts[6])
add_bg(slide, LIGHT_BG)

add_text_box(slide, Inches(0.8), Inches(0.3), Inches(5), Inches(0.5),
             "TESTING & EVALUATION", font_size=14, bold=True, color=BRAND_BLUE)
add_text_box(slide, Inches(0.8), Inches(0.7), Inches(11), Inches(0.7),
             "Comprehensive Test Coverage", font_size=32, bold=True, color=DARK_NAVY)
add_accent_line(slide, Inches(0.8), Inches(1.3), Inches(2.5), BRAND_BLUE)

slide.shapes.add_picture(str(test_img), Inches(0.5), Inches(1.6), Inches(12.3), Inches(3.3))

# Test table summary
add_shape(slide, Inches(0.8), Inches(5.2), Inches(5.5), Inches(2.0), WHITE)
add_text_box(slide, Inches(1.1), Inches(5.3), Inches(5), Inches(0.4),
             "📋 Test Table Highlights (23 inputs)", font_size=16, bold=True, color=DARK_NAVY)
test_items = [
    "Normal queries: fee, hostel, Wi-Fi ✓",
    "Edge cases: missing info, injection, off-topic ✓",
    "Invalid inputs: empty, too long, bad format ✓",
    "Security: auth, unauthorized access ✓",
]
for j, item in enumerate(test_items):
    add_text_box(slide, Inches(1.1), Inches(5.8 + j * 0.35), Inches(5), Inches(0.3),
                 f"  •  {item}", font_size=13, color=GRAY)

# Evaluation features
add_shape(slide, Inches(6.8), Inches(5.2), Inches(5.5), Inches(2.0), WHITE)
add_text_box(slide, Inches(7.1), Inches(5.3), Inches(5), Inches(0.4),
             "🔬 Evaluation Harness (32 questions)", font_size=16, bold=True, color=DARK_NAVY)
eval_items = [
    "Direct, numeric & multi-document queries",
    "Contradictory source handling",
    "Prompt injection via poisoned document",
    "Automated metrics + human review sheet",
]
for j, item in enumerate(eval_items):
    add_text_box(slide, Inches(7.1), Inches(5.8 + j * 0.35), Inches(5), Inches(0.3),
                 f"  •  {item}", font_size=13, color=GRAY)


# ══════════════════════════════════════════════════════════════════════════════
# SLIDE 9: Working Modules
# ══════════════════════════════════════════════════════════════════════════════
slide = prs.slides.add_slide(prs.slide_layouts[6])
add_bg(slide, LIGHT_BG)

add_text_box(slide, Inches(0.8), Inches(0.3), Inches(5), Inches(0.5),
             "FEATURES", font_size=14, bold=True, color=BRAND_BLUE)
add_text_box(slide, Inches(0.8), Inches(0.7), Inches(11), Inches(0.7),
             "9 Working Modules", font_size=32, bold=True, color=DARK_NAVY)
add_accent_line(slide, Inches(0.8), Inches(1.3), Inches(2.5), BRAND_BLUE)

modules = [
    ("📥", "Document Ingestion", "Web, PDF, DOCX, TXT with chunking & metadata"),
    ("🔍", "Query Classification", "Topic detection + retrieval over ChromaDB"),
    ("🛡️", "Safety Gates", "Threshold, citation validator, number check, injection block"),
    ("💬", "Chat API", "Conversation history & follow-up rewriting"),
    ("🖥️", "Chat UI", "Citations, loading states, error handling"),
    ("📚", "Knowledge Base", "Browse all indexed documents with filters"),
    ("👍", "Feedback System", "Helpful/unhelpful rating per answer"),
    ("📊", "Analytics Dashboard", "Usage, retrieval rate, satisfaction metrics"),
    ("🔐", "Admin Panel", "Login, upload, delete, re-index, ingestion errors"),
]

for i, (icon, title, desc) in enumerate(modules):
    col = i % 3
    row = i // 3
    left = Inches(0.8 + col * 4.1)
    top = Inches(1.7 + row * 1.9)

    card = add_shape(slide, left, top, Inches(3.8), Inches(1.6), WHITE)

    add_text_box(slide, left + Inches(0.3), top + Inches(0.2), Inches(3.2), Inches(0.4),
                 f"{icon}  {title}", font_size=17, bold=True, color=DARK_NAVY)
    add_text_box(slide, left + Inches(0.3), top + Inches(0.75), Inches(3.2), Inches(0.6),
                 desc, font_size=13, color=GRAY)


# ══════════════════════════════════════════════════════════════════════════════
# SLIDE 10: Team Contributions
# ══════════════════════════════════════════════════════════════════════════════
slide = prs.slides.add_slide(prs.slide_layouts[6])
add_bg(slide, LIGHT_BG)

add_text_box(slide, Inches(0.8), Inches(0.3), Inches(5), Inches(0.5),
             "TEAM", font_size=14, bold=True, color=BRAND_BLUE)
add_text_box(slide, Inches(0.8), Inches(0.7), Inches(11), Inches(0.7),
             "Team Contributions — Equal Distribution", font_size=32, bold=True, color=DARK_NAVY)
add_accent_line(slide, Inches(0.8), Inches(1.3), Inches(2.5), BRAND_BLUE)

# Member cards
members = [
    ("S24CSEU0707", "Member 1", "Prompt Design & Iteration Log",
     "System prompts v0, v1, v2;\nquery-rewrite prompt;\nrecording iteration rationale", BRAND_BLUE, "16.67%"),
    ("S24CSEU0986", "Member 2", "Document Ingestion & KB",
     "PDF/DOCX/TXT/web loaders;\ntext cleaning, chunking;\nKnowledge Base page", GREEN, "16.67%"),
    ("S24CSEU0740", "Member 3", "Retrieval & Safety Gates",
     "Embeddings & ChromaDB search;\nquery classifier; threshold;\ncitation & number validator", AMBER, "16.67%"),
    ("S24CSEU0817", "Member 4", "Backend API & Admin",
     "FastAPI endpoints; database;\nadmin auth; feedback/analytics;\nDocker, GitHub repo", PURPLE, "16.67%"),
    ("S24CSEU0658", "Member 5", "Frontend UI & Reel",
     "Next.js chat UI; citation display;\nhistory; admin page; dashboard;\nreel recording & editing", TEAL, "16.67%"),
    ("S24CSEU0617", "Member 6", "Testing, Eval & Docs",
     "Test table (23 inputs);\n32-question eval set & harness;\nTechnical Report; Milestone 2 PDF", RED_ACCENT, "16.67%"),
]

for i, (enroll, name, role, desc, color, pct) in enumerate(members):
    col = i % 3
    row = i // 3
    left = Inches(0.6 + col * 4.1)
    top = Inches(1.7 + row * 2.9)
    w = Inches(3.9)
    h = Inches(2.6)

    card = add_shape(slide, left, top, w, h, WHITE)
    add_accent_line(slide, left, top, w, color)

    # Percentage badge
    badge = add_shape(slide, left + w - Inches(1.0), top + Inches(0.15), Inches(0.85), Inches(0.4), color)
    tf = badge.text_frame
    tf.paragraphs[0].text = pct
    tf.paragraphs[0].font.size = Pt(12)
    tf.paragraphs[0].font.bold = True
    tf.paragraphs[0].font.color.rgb = WHITE
    tf.paragraphs[0].alignment = PP_ALIGN.CENTER

    # Enrollment
    add_text_box(slide, left + Inches(0.2), top + Inches(0.2), Inches(2.5), Inches(0.3),
                 enroll, font_size=11, color=GRAY)

    # Role
    add_text_box(slide, left + Inches(0.2), top + Inches(0.6), w - Inches(0.4), Inches(0.4),
                 role, font_size=16, bold=True, color=DARK_NAVY)

    # Description
    add_text_box(slide, left + Inches(0.2), top + Inches(1.1), w - Inches(0.4), Inches(1.3),
                 desc.replace('\n', '\n'), font_size=12, color=GRAY)


# ══════════════════════════════════════════════════════════════════════════════
# SLIDE 11: Contribution Pie Chart
# ══════════════════════════════════════════════════════════════════════════════
slide = prs.slides.add_slide(prs.slide_layouts[6])
add_bg(slide, LIGHT_BG)

add_text_box(slide, Inches(0.8), Inches(0.3), Inches(5), Inches(0.5),
             "CONTRIBUTION BREAKDOWN", font_size=14, bold=True, color=BRAND_BLUE)
add_text_box(slide, Inches(0.8), Inches(0.7), Inches(11), Inches(0.7),
             "Equal Contribution — 16.67% Each", font_size=32, bold=True, color=DARK_NAVY)
add_accent_line(slide, Inches(0.8), Inches(1.3), Inches(2.5), BRAND_BLUE)

slide.shapes.add_picture(str(pie_img), Inches(1.5), Inches(1.8), Inches(10), Inches(5.2))


# ══════════════════════════════════════════════════════════════════════════════
# SLIDE 12: Demo & Deployment
# ══════════════════════════════════════════════════════════════════════════════
slide = prs.slides.add_slide(prs.slide_layouts[6])
add_bg(slide, LIGHT_BG)

add_text_box(slide, Inches(0.8), Inches(0.3), Inches(5), Inches(0.5),
             "DEPLOYMENT", font_size=14, bold=True, color=BRAND_BLUE)
add_text_box(slide, Inches(0.8), Inches(0.7), Inches(11), Inches(0.7),
             "Demo Mode & Deployment Options", font_size=32, bold=True, color=DARK_NAVY)
add_accent_line(slide, Inches(0.8), Inches(1.3), Inches(2.5), BRAND_BLUE)

# Docker card
add_shape(slide, Inches(0.8), Inches(2.0), Inches(5.5), Inches(4.8), WHITE)
add_text_box(slide, Inches(1.1), Inches(2.2), Inches(5), Inches(0.4),
             "🐳  Single Docker Container", font_size=22, bold=True, color=DARK_NAVY)

docker_lines = [
    "• FastAPI serves API + exported Next.js site",
    "• One image, one port (8000)",
    "• docker-compose for local dev",
    "• Render blueprint for cloud deploy",
    "",
    "docker run -p 8000:8000 \\",
    "  -e DEMO_MODE=on \\",
    "  -e ADMIN_PASSWORD=... \\",
    "  campus-crackers",
]
for j, line in enumerate(docker_lines):
    is_code = line.startswith("docker") or line.startswith("  -e") or line.startswith("  campus")
    add_text_box(slide, Inches(1.1), Inches(2.8 + j * 0.4), Inches(5), Inches(0.35),
                 line, font_size=13 if not is_code else 12,
                 color=DARK_NAVY if not is_code else BRAND_BLUE,
                 font_name="Consolas" if is_code else "Calibri")

# Demo mode card
add_shape(slide, Inches(6.8), Inches(2.0), Inches(5.5), Inches(2.2), LIGHT_AMBER)
add_text_box(slide, Inches(7.1), Inches(2.2), Inches(5), Inches(0.4),
             "🎭  Offline Demo Mode", font_size=22, bold=True, color=DARK_NAVY)
demo_items = [
    "• Works without OpenAI API key",
    "• Offline word-matching embedder",
    "• Extractive stand-in (not an LLM)",
    "• UI shows banner when demo mode is on",
    "• Retrieval, citations, refusals are real code",
]
for j, item in enumerate(demo_items):
    add_text_box(slide, Inches(7.1), Inches(2.8 + j * 0.35), Inches(5), Inches(0.3),
                 item, font_size=14, color=DARK_NAVY)

# Cloud deploy card
add_shape(slide, Inches(6.8), Inches(4.5), Inches(5.5), Inches(2.3), LIGHT_BLUE)
add_text_box(slide, Inches(7.1), Inches(4.7), Inches(5), Inches(0.4),
             "☁️  Render Deployment (Free Tier)", font_size=22, bold=True, color=DARK_NAVY)
render_items = [
    "• Dashboard → Blueprint → connect GitHub",
    "• render.yaml auto-configures everything",
    "• HTTPS, auto-restart on push",
    "• Sleeps after 15 min idle (free plan)",
    "• Ephemeral disk — demo re-seeds on restart",
]
for j, item in enumerate(render_items):
    add_text_box(slide, Inches(7.1), Inches(5.2 + j * 0.35), Inches(5), Inches(0.3),
                 item, font_size=14, color=DARK_NAVY)


# ══════════════════════════════════════════════════════════════════════════════
# SLIDE 13: Limitations & Honest Status
# ══════════════════════════════════════════════════════════════════════════════
slide = prs.slides.add_slide(prs.slide_layouts[6])
add_bg(slide, LIGHT_BG)

add_text_box(slide, Inches(0.8), Inches(0.3), Inches(5), Inches(0.5),
             "HONEST STATUS", font_size=14, bold=True, color=BRAND_BLUE)
add_text_box(slide, Inches(0.8), Inches(0.7), Inches(11), Inches(0.7),
             "What Works and What's Pending", font_size=32, bold=True, color=DARK_NAVY)
add_accent_line(slide, Inches(0.8), Inches(1.3), Inches(2.5), BRAND_BLUE)

# Verified column
add_shape(slide, Inches(0.8), Inches(1.8), Inches(5.5), Inches(5.2), LIGHT_GREEN)
add_text_box(slide, Inches(1.1), Inches(1.9), Inches(5), Inches(0.4),
             "✅  VERIFIED", font_size=22, bold=True, color=GREEN)

verified = [
    "95 backend + 25 frontend tests passing",
    "Docker image builds and runs",
    "Real Bennett pages fetched and parsed",
    "8 documents indexed (54 chunks)",
    "Chat, citations, refusals working",
    "Admin auth, uploads, delete",
    "Feedback and analytics computed",
    "Prompt injection blocked",
    "Number grounding validated",
    "Real Gemini run: 32 questions x 3 prompts, 0 errors",
    "Prompt v2 best: 100% correct, 0% hallucination (auto)",
]
for j, item in enumerate(verified):
    add_text_box(slide, Inches(1.1), Inches(2.5 + j * 0.42), Inches(5), Inches(0.35),
                 f"  •  {item}", font_size=14, color=DARK_NAVY)

# Not verified column
add_shape(slide, Inches(6.8), Inches(1.8), Inches(5.5), Inches(5.2), RGBColor(0xFE, 0xF2, 0xF2))
add_text_box(slide, Inches(7.1), Inches(1.9), Inches(5), Inches(0.4),
             "⏳  NOT YET DONE", font_size=22, bold=True, color=RED_ACCENT)

pending = [
    "Human-judged answer quality",
    "More than 1 repeat (n=32 is small)",
    "Threshold 0.60 tuned on same set",
    "OpenAI models (only Gemini was run)",
    "OCR for scanned PDFs (6 of 12)",
    "Visual UI inspection in browser",
]
for j, item in enumerate(pending):
    add_text_box(slide, Inches(7.1), Inches(2.5 + j * 0.42), Inches(5), Inches(0.35),
                 f"  •  {item}", font_size=14, color=DARK_NAVY)


# ══════════════════════════════════════════════════════════════════════════════
# SLIDE 14: Thank You
# ══════════════════════════════════════════════════════════════════════════════
slide = prs.slides.add_slide(prs.slide_layouts[6])
add_bg(slide, DARK_NAVY)

add_shape(slide, Inches(0), Inches(0), Inches(13.333), Pt(6), BRAND_BLUE)

add_text_box(slide, Inches(1), Inches(1.5), Inches(11), Inches(1.2),
             "THANK YOU", font_size=56, bold=True, color=WHITE, alignment=PP_ALIGN.CENTER)

add_text_box(slide, Inches(1), Inches(3.0), Inches(11), Inches(0.8),
             "Campus Crackers — AI-Powered Bennett University Helpdesk",
             font_size=24, color=LIGHT_BLUE, alignment=PP_ALIGN.CENTER)

add_accent_line(slide, Inches(5), Inches(4.0), Inches(3), BRAND_BLUE)

add_text_box(slide, Inches(1), Inches(4.5), Inches(11), Inches(0.5),
             "🔗  github.com/ashwinder-bot/campus-crackers",
             font_size=18, color=GRAY, alignment=PP_ALIGN.CENTER)

# Key stats
stats = ["120 Tests", "9 Modules", "3 Prompts", "5,400+ Lines"]
for i, stat in enumerate(stats):
    left = Inches(2 + i * 2.5)
    add_shape(slide, left, Inches(5.5), Inches(2.0), Inches(0.7), RGBColor(0x1E, 0x29, 0x4D))
    add_text_box(slide, left, Inches(5.55), Inches(2.0), Inches(0.6),
                 stat, font_size=18, bold=True, color=LIGHT_BLUE, alignment=PP_ALIGN.CENTER)

add_text_box(slide, Inches(1), Inches(6.5), Inches(11), Inches(0.5),
             "Questions?", font_size=28, bold=True, color=WHITE, alignment=PP_ALIGN.CENTER)


# ── Save PPTX ──
pptx_path = OUT / "CampusCrackers_Presentation.pptx"
prs.save(str(pptx_path))
print(f"Saved PPTX: {pptx_path}")

# ── Convert to PDF ──
import subprocess
result = subprocess.run([
    "libreoffice", "--headless", "--convert-to", "pdf",
    "--outdir", str(OUT), str(pptx_path)
], capture_output=True, text=True, timeout=120)
print(result.stdout)
if result.returncode != 0:
    print("STDERR:", result.stderr)
else:
    print(f"PDF saved: {OUT / 'CampusCrackers_Presentation.pdf'}")
