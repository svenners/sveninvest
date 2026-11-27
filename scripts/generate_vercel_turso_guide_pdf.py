import os
import sys
from pathlib import Path
from datetime import datetime
from reportlab.lib.pagesizes import letter
from reportlab.lib import colors
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
from reportlab.platypus import (
    SimpleDocTemplate, Paragraph, Spacer, Table, TableStyle, HRFlowable
)
from reportlab.pdfgen import canvas

class NumberedCanvas(canvas.Canvas):
    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self._saved_page_states = []

    def showPage(self):
        self._saved_page_states.append(dict(self.__dict__))
        self._startPage()

    def save(self):
        num_pages = len(self._saved_page_states)
        for state in self._saved_page_states:
            self.__dict__.update(state)
            self.draw_page_decorations(num_pages)
            super().showPage()
        super().save()

    def draw_page_decorations(self, page_count):
        self.saveState()
        self.setFont("Helvetica", 9)
        self.setFillColor(colors.HexColor("#64748B"))
        
        # Header (pages after first)
        if self._pageNumber > 1:
            self.drawString(40, 755, "SvenInvest — Vercel & Turso Cloud Migration Manual")
            self.setStrokeColor(colors.HexColor("#E2E8F0"))
            self.setLineWidth(0.5)
            self.line(40, 748, 572, 748)

        # Footer
        self.setStrokeColor(colors.HexColor("#E2E8F0"))
        self.setLineWidth(0.5)
        self.line(40, 42, 572, 42)
        
        self.drawString(40, 30, f"Generated for Svenners • {datetime.now().strftime('%B %Y')}")
        page_str = f"Page {self._pageNumber} of {page_count}"
        self.drawRightString(572, 30, page_str)
        self.restoreState()

def create_pdf(output_paths):
    target_primary = output_paths[0]
    doc = SimpleDocTemplate(
        str(target_primary),
        pagesize=letter,
        leftMargin=40,
        rightMargin=40,
        topMargin=50,
        bottomMargin=50
    )

    styles = getSampleStyleSheet()
    
    turso_teal = colors.HexColor("#0D9488")       # Teal 600
    dark_neutral = colors.HexColor("#0F172A")     # Slate 900
    border_color = colors.HexColor("#E2E8F0")     # Slate 200
    code_bg = colors.HexColor("#0F172A")          # Dark console bg
    callout_bg = colors.HexColor("#F0FDFA")       # Teal 50

    title_style = ParagraphStyle(
        'DocTitle',
        parent=styles['Normal'],
        fontName='Helvetica-Bold',
        fontSize=24,
        leading=28,
        textColor=dark_neutral,
        spaceAfter=4
    )

    subtitle_style = ParagraphStyle(
        'DocSubTitle',
        parent=styles['Normal'],
        fontName='Helvetica',
        fontSize=12,
        leading=16,
        textColor=turso_teal,
        spaceAfter=15
    )

    h1_style = ParagraphStyle(
        'Heading1_Custom',
        parent=styles['Normal'],
        fontName='Helvetica-Bold',
        fontSize=14,
        leading=18,
        textColor=dark_neutral,
        spaceBefore=12,
        spaceAfter=6,
        keepWithNext=True
    )

    h2_style = ParagraphStyle(
        'Heading2_Custom',
        parent=styles['Normal'],
        fontName='Helvetica-Bold',
        fontSize=11,
        leading=14,
        textColor=turso_teal,
        spaceBefore=8,
        spaceAfter=4,
        keepWithNext=True
    )

    body_style = ParagraphStyle(
        'Body_Custom',
        parent=styles['Normal'],
        fontName='Helvetica',
        fontSize=9.5,
        leading=13.5,
        textColor=dark_neutral,
        spaceAfter=5
    )

    bullet_style = ParagraphStyle(
        'Bullet_Custom',
        parent=body_style,
        leftIndent=14,
        firstLineIndent=-10,
        spaceAfter=3
    )

    code_style = ParagraphStyle(
        'CodeStyle',
        parent=styles['Normal'],
        fontName='Courier',
        fontSize=8.5,
        leading=11.5,
        textColor=colors.HexColor("#E2E8F0")
    )

    table_cell = ParagraphStyle(
        'TableCell',
        parent=body_style,
        fontSize=8.5,
        leading=11.5,
        spaceAfter=0
    )

    table_header = ParagraphStyle(
        'TableHeader',
        parent=body_style,
        fontName='Helvetica-Bold',
        fontSize=8.5,
        leading=11.5,
        textColor=colors.white,
        spaceAfter=0
    )

    def code_box(code_text):
        escaped = code_text.replace('&', '&amp;').replace('<', '&lt;').replace('>', '&gt;')
        p = Paragraph(f"<font face='Courier'>{escaped}</font>", code_style)
        t = Table([[p]], colWidths=[532])
        t.setStyle(TableStyle([
            ('BACKGROUND', (0,0), (-1,-1), code_bg),
            ('PADDING', (0,0), (-1,-1), 7),
            ('VALIGN', (0,0), (-1,-1), 'MIDDLE'),
        ]))
        return t

    def callout_box(text, prefix="TURSO ADVANTAGE:"):
        escaped = text.replace('&', '&amp;').replace('<', '&lt;').replace('>', '&gt;')
        content = f"<b><font color='#0D9488'>{prefix}</font></b> {escaped}"
        p = Paragraph(content, body_style)
        t = Table([[p]], colWidths=[532])
        t.setStyle(TableStyle([
            ('BACKGROUND', (0,0), (-1,-1), callout_bg),
            ('BOX', (0,0), (-1,-1), 1, colors.HexColor("#99F6E4")),
            ('PADDING', (0,0), (-1,-1), 7),
            ('VALIGN', (0,0), (-1,-1), 'MIDDLE'),
        ]))
        return t

    story = []

    # Title & Metadata
    story.append(Paragraph("SvenInvest Serverless Migration", title_style))
    story.append(Paragraph("Zero-Maintenance Cloud Deployment: Vercel + Turso Cloud SQLite", subtitle_style))
    story.append(HRFlowable(width="100%", thickness=1.5, color=turso_teal, spaceBefore=0, spaceAfter=10))

    # Architecture Overview
    story.append(Paragraph("1. Why Turso is the Ideal Choice", h1_style))
    story.append(Paragraph(
        "<b>Turso</b> is a cloud-native database platform built on <b>LibSQL</b> (the open-source fork of SQLite). "
        "Because SvenInvest was engineered around SQLite, Turso provides <b>100% native dialect compatibility</b> while solving the project limits of other platforms:",
        body_style
    ))
    story.append(callout_box(
        "Turso's free Starter tier includes up to <b>500 databases</b>, <b>9 GB total storage</b>, and <b>1 billion row reads/month</b>. "
        "You will never run out of free project slots for SvenInvest or any future apps you build!",
        "500 DATABASES FREE:"
    ))
    story.append(Spacer(1, 6))

    arch_data = [
        [Paragraph("Component", table_header), Paragraph("Previous Setup (GCP VM)", table_header), Paragraph("Serverless (Vercel + Turso)", table_header)],
        [Paragraph("<b>Compute</b>", table_cell), Paragraph("Docker on e2-micro VM (24/7 process)", table_cell), Paragraph("Vercel Python Serverless ASGI (`api/index.py`)", table_cell)],
        [Paragraph("<b>Database</b>", table_cell), Paragraph("Local file (`data/sveninvest.db`)", table_cell), Paragraph("Turso Cloud SQLite via HTTP Pipeline API", table_cell)],
        [Paragraph("<b>Auto-Sync</b>", table_cell), Paragraph("In-memory `asyncio` background loop", table_cell), Paragraph("Vercel Cron (`GET /api/cron/sync` every 6h)", table_cell)],
        [Paragraph("<b>Free Limit</b>", table_cell), Paragraph("1 VM per account", table_cell), Paragraph("500 databases on Turso / Unlimited Vercel sites", table_cell)]
    ]
    t_arch = Table(arch_data, colWidths=[90, 200, 242])
    t_arch.setStyle(TableStyle([
        ('BACKGROUND', (0,0), (-1,0), turso_teal),
        ('GRID', (0,0), (-1,-1), 0.5, border_color),
        ('PADDING', (0,0), (-1,-1), 5),
        ('VALIGN', (0,0), (-1,-1), 'MIDDLE'),
    ]))
    story.append(t_arch)
    story.append(Spacer(1, 8))

    # Step 1: Create Database on Turso
    story.append(Paragraph("2. Step 1: Create Your Turso Database (2 Minutes)", h1_style))
    story.append(Paragraph(
        "1. Go to <b>https://turso.tech</b> and click <b>Start for Free</b> (Sign in with your GitHub account).<br/>"
        "2. Click <b>Create Database</b> &rarr; enter a name (e.g. <code>sveninvest</code>) and choose your preferred region (e.g. Frankfurt / EU Central).<br/>"
        "3. Once created, copy the <b>Database URL</b>:<br/>"
        "&nbsp;&nbsp;&nbsp;&nbsp;<code>libsql://sveninvest-yourusername.turso.io</code><br/>"
        "4. Click <b>Create Token</b> (or generate token in dashboard) &rarr; copy the <b>Auth Token</b> (JWT string starting with `ey...`).",
        body_style
    ))
    story.append(Spacer(1, 6))

    # Step 2: Migrate data
    story.append(Paragraph("3. Step 2: Migrate Your Local Data to Turso", h1_style))
    story.append(Paragraph(
        "A dedicated migration script has been generated at <code>scripts/migrate_to_turso.py</code>. "
        "It connects to your local SQLite database, creates identical schemas on Turso, and uploads all your records:",
        body_style
    ))
    story.append(code_box(".\\.venv\\Scripts\\python.exe scripts/migrate_to_turso.py --url \"libsql://sveninvest-xxx.turso.io\" --token \"YOUR_AUTH_TOKEN\""))
    story.append(Spacer(1, 6))
    story.append(Paragraph(
        "This tool migrates Settings, ECB FX Rates, Holdings, Transactions, Snapshots, Dividends, and Benchmark Cache in seconds.",
        body_style
    ))
    story.append(Spacer(1, 6))

    # Step 3: Deploy to Vercel
    story.append(Paragraph("4. Step 3: Deploy to Vercel", h1_style))
    story.append(Paragraph("<b>Option A: Deploy via GitHub (Recommended)</b>", h2_style))
    story.append(Paragraph(
        "1. Push your repository to GitHub (`git add .`, `git commit -m \"Configure Turso and Vercel\"`, `git push origin main`).<br/>"
        "2. In the <b>Vercel Dashboard</b> (https://vercel.com/dashboard), click <b>Add New... &gt; Project</b> and import your repo.<br/>"
        "3. In the <b>Environment Variables</b> section, configure the following keys:",
        body_style
    ))

    env_data = [
        [Paragraph("Variable Name", table_header), Paragraph("Required?", table_header), Paragraph("Description & Value", table_header)],
        [Paragraph("`TURSO_DATABASE_URL`", table_cell), Paragraph("<b>Yes</b>", table_cell), Paragraph("`libsql://sveninvest-[username].turso.io`", table_cell)],
        [Paragraph("`TURSO_AUTH_TOKEN`", table_cell), Paragraph("<b>Yes</b>", table_cell), Paragraph("Your Turso Auth Token (JWT string)", table_cell)],
        [Paragraph("`ADMIN_PASSWORD`", table_cell), Paragraph("Optional", table_cell), Paragraph("Protects dashboard with HTTP Basic Auth.", table_cell)],
        [Paragraph("`CRON_SECRET`", table_cell), Paragraph("Recommended", table_cell), Paragraph("Random 32-character string to secure auto-sync cron runs.", table_cell)]
    ]
    t_env = Table(env_data, colWidths=[130, 65, 337])
    t_env.setStyle(TableStyle([
        ('BACKGROUND', (0,0), (-1,0), turso_teal),
        ('GRID', (0,0), (-1,-1), 0.5, border_color),
        ('PADDING', (0,0), (-1,-1), 5),
        ('VALIGN', (0,0), (-1,-1), 'MIDDLE'),
    ]))
    story.append(t_env)
    story.append(Spacer(1, 6))
    story.append(Paragraph("4. Click <b>Deploy</b>. Vercel will bundle and launch your serverless app instantly.", body_style))

    story.append(Paragraph("<b>Option B: Deploy via Vercel CLI</b>", h2_style))
    story.append(code_box("npm install -g vercel\nvercel login\nvercel --prod"))
    story.append(Spacer(1, 8))

    # Step 4: Scheduled Sync & Operations
    story.append(Paragraph("5. Step 4: Automated Auto-Sync & Verification", h1_style))
    story.append(Paragraph(
        "• <b>Background Auto-Sync</b>: <code>vercel.json</code> is pre-configured to trigger <code>GET /api/cron/sync</code> every 6 hours.<br/>"
        "• <b>Health Check</b>: Visit <code>https://your-app.vercel.app/health</code> &rarr; Returns <code>{\"status\":\"ok\"}</code>.<br/>"
        "• <b>Dashboard</b>: Open <code>https://your-app.vercel.app</code> to view live holdings, charts, dividends, and performance reports.<br/>"
        "• <b>Dual-Mode Local Development</b>: Running <code>.\\run.bat</code> on your PC still works! Without environment variables, it uses local SQLite. If you set <code>TURSO_DATABASE_URL</code> locally, your PC queries and updates your live Turso cloud database.",
        body_style
    ))
    story.append(Spacer(1, 10))
    story.append(callout_box("Once your Vercel URL is live and verified, you can safely shut down your Google Cloud VM!", "COMPLETION:"))

    doc.build(story, canvasmaker=NumberedCanvas)
    for sec in output_paths[1:]:
        import shutil
        shutil.copyfile(str(target_primary), str(sec))

if __name__ == "__main__":
    out1 = Path(r"c:\Users\Svenners\Documents\SvenInvest\Vercel_Turso_Deployment_Guide.pdf")
    out2 = Path(r"c:\Users\Svenners\Documents\Vercel_Turso_Deployment_Guide.pdf")
    create_pdf([out1, out2])
    print(f"Generated PDF at:\n  - {out1}\n  - {out2}")
