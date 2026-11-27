import os
import sys
from pathlib import Path
from datetime import datetime
from reportlab.lib.pagesizes import letter
from reportlab.lib import colors
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
from reportlab.platypus import (
    SimpleDocTemplate, Paragraph, Spacer, Table, TableStyle, PageBreak, HRFlowable, KeepTogether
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
            self.drawString(40, 755, "SvenInvest — Vercel & Supabase Cloud Migration Manual")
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
    
    primary_color = colors.HexColor("#0284C7")    # Sky Blue 600
    dark_neutral = colors.HexColor("#0F172A")     # Slate 900
    subtext_color = colors.HexColor("#475569")    # Slate 600
    border_color = colors.HexColor("#E2E8F0")     # Slate 200
    code_bg = colors.HexColor("#0F172A")          # Dark console bg
    callout_bg = colors.HexColor("#F0F9FF")       # Sky 50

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
        textColor=primary_color,
        spaceAfter=15
    )

    h1_style = ParagraphStyle(
        'Heading1_Custom',
        parent=styles['Normal'],
        fontName='Helvetica-Bold',
        fontSize=15,
        leading=19,
        textColor=dark_neutral,
        spaceBefore=14,
        spaceAfter=8,
        keepWithNext=True
    )

    h2_style = ParagraphStyle(
        'Heading2_Custom',
        parent=styles['Normal'],
        fontName='Helvetica-Bold',
        fontSize=12,
        leading=15,
        textColor=primary_color,
        spaceBefore=10,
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
        spaceAfter=6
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
            ('TOPPADDING', (0,0), (-1,-1), 6),
            ('BOTTOMPADDING', (0,0), (-1,-1), 6),
            ('LEFTPADDING', (0,0), (-1,-1), 8),
            ('RIGHTPADDING', (0,0), (-1,-1), 8),
            ('VALIGN', (0,0), (-1,-1), 'MIDDLE'),
        ]))
        return t

    def callout_box(text, prefix="NOTE:"):
        escaped = text.replace('&', '&amp;').replace('<', '&lt;').replace('>', '&gt;')
        content = f"<b><font color='#0284C7'>{prefix}</font></b> {escaped}"
        p = Paragraph(content, body_style)
        t = Table([[p]], colWidths=[532])
        t.setStyle(TableStyle([
            ('BACKGROUND', (0,0), (-1,-1), callout_bg),
            ('BOX', (0,0), (-1,-1), 1, colors.HexColor("#BAE6FD")),
            ('PADDING', (0,0), (-1,-1), 8),
            ('VALIGN', (0,0), (-1,-1), 'MIDDLE'),
        ]))
        return t

    story = []

    # Title & Metadata
    story.append(Paragraph("SvenInvest Serverless Migration", title_style))
    story.append(Paragraph("Complete Deployment & Operations Manual: Vercel + Supabase Cloud Database", subtitle_style))
    story.append(HRFlowable(width="100%", thickness=1.5, color=primary_color, spaceBefore=0, spaceAfter=12))

    # Architecture Overview
    story.append(Paragraph("1. Architecture Overview", h1_style))
    story.append(Paragraph(
        "By migrating SvenInvest from a stateful VM to <b>Vercel Serverless Functions</b> and <b>Supabase PostgreSQL</b>, "
        "you eliminate all VM server maintenance, patching, and OS upgrades while maintaining full portfolio tracking capabilities:",
        body_style
    ))

    arch_data = [
        [Paragraph("Component", table_header), Paragraph("Previous Setup (VM)", table_header), Paragraph("New Serverless Architecture", table_header)],
        [Paragraph("<b>Compute</b>", table_cell), Paragraph("Docker container on Linux VM", table_cell), Paragraph("Vercel Python Serverless ASGI (`api/index.py`)", table_cell)],
        [Paragraph("<b>Database</b>", table_cell), Paragraph("Local SQLite file (`data/sveninvest.db`)", table_cell), Paragraph("Supabase Managed PostgreSQL with SSL Pooler", table_cell)],
        [Paragraph("<b>Auto-Sync</b>", table_cell), Paragraph("In-memory `asyncio` 24/7 background loop", table_cell), Paragraph("Vercel Cron (`/api/cron/sync` every 6 hours)", table_cell)],
        [Paragraph("<b>Hosting Cost</b>", table_cell), Paragraph("Free tier VM (subject to GCP limits)", table_cell), Paragraph("100% Free on Vercel Hobby + Supabase Free", table_cell)],
        [Paragraph("<b>Local Fallback</b>", table_cell), Paragraph("Identical", table_cell), Paragraph("Dual-mode: runs on SQLite locally or Supabase", table_cell)]
    ]
    t_arch = Table(arch_data, colWidths=[100, 200, 232])
    t_arch.setStyle(TableStyle([
        ('BACKGROUND', (0,0), (-1,0), primary_color),
        ('GRID', (0,0), (-1,-1), 0.5, border_color),
        ('PADDING', (0,0), (-1,-1), 5),
        ('VALIGN', (0,0), (-1,-1), 'MIDDLE'),
    ]))
    story.append(t_arch)
    story.append(Spacer(1, 10))

    # Phase 1: Supabase Configuration
    story.append(Paragraph("2. Phase 1: Retrieve Your Supabase Connection String", h1_style))
    story.append(Paragraph(
        "Supabase provides both direct and pooled PostgreSQL connection strings. Because Vercel uses ephemeral serverless functions, "
        "the <b>Connection Pooling URI (port 6543)</b> is strongly recommended to handle short-lived database connections:",
        body_style
    ))
    story.append(Paragraph("• Step 1: Open your <b>Supabase Dashboard</b> at <font color='#0284C7'>https://supabase.com/dashboard</font>.", bullet_style))
    story.append(Paragraph("• Step 2: Select your project and navigate to <b>Project Settings (gear icon) &gt; Database</b>.", bullet_style))
    story.append(Paragraph("• Step 3: Scroll down to <b>Connection String</b> and select the <b>URI</b> tab.", bullet_style))
    story.append(Paragraph("• Step 4: Toggle <b>Connection Pooling</b> (Mode: Transaction, Port: 6543) and copy the URI.", bullet_style))
    story.append(Paragraph("• Step 5: Replace <code>[YOUR-PASSWORD]</code> with your actual database master password.", bullet_style))
    story.append(Spacer(1, 4))
    story.append(code_box("postgresql://postgres.[PROJECT-REF]:[PASSWORD]@aws-0-[REGION].pooler.supabase.com:6543/postgres?sslmode=require"))
    story.append(Spacer(1, 10))

    # Phase 2: One-Command Migration
    story.append(Paragraph("3. Phase 2: One-Command Data Migration", h1_style))
    story.append(Paragraph(
        "A dedicated migration utility is included in your project repository at <code>scripts/migrate_to_supabase.py</code>. "
        "It connects to your local SQLite database, provisions all schemas in Supabase, and copies over your data without data loss:",
        body_style
    ))
    story.append(code_box(".\\.venv\\Scripts\\python.exe scripts/migrate_to_supabase.py --url \"postgresql://postgres.xxx:pass@host:6543/postgres?sslmode=require\""))
    story.append(Spacer(1, 6))
    story.append(callout_box("The script automatically copies your Settings, ECB FX Rates, Holdings, Transactions, Snapshots, Dividends, and Benchmark Cache, and resets PostgreSQL auto-increment sequences.", "AUTOMATION:"))
    story.append(Spacer(1, 10))

    # Phase 3: Vercel Deployment
    story.append(Paragraph("4. Phase 3: Deploying to Vercel", h1_style))
    story.append(Paragraph(
        "Your project already contains the pre-configured <code>api/index.py</code> serverless handler and <code>vercel.json</code> orchestration file.",
        body_style
    ))
    story.append(Paragraph("<b>Option A: Deploy via GitHub (Recommended)</b>", h2_style))
    story.append(Paragraph("1. Push your repository to your GitHub account (`git push origin main`).", bullet_style))
    story.append(Paragraph("2. Go to <b>Vercel Dashboard</b> &gt; <b>Add New...</b> &gt; <b>Project</b> &gt; Import your repository.", bullet_style))
    story.append(Paragraph("3. Under <b>Environment Variables</b>, add the following three keys:", bullet_style))

    env_data = [
        [Paragraph("Variable Name", table_header), Paragraph("Required?", table_header), Paragraph("Description & Value", table_header)],
        [Paragraph("`DATABASE_URL`", table_cell), Paragraph("<b>Yes</b>", table_cell), Paragraph("Your Supabase connection pooling URI.", table_cell)],
        [Paragraph("`ADMIN_PASSWORD`", table_cell), Paragraph("Optional", table_cell), Paragraph("Protects your portfolio dashboard with HTTP Basic Auth.", table_cell)],
        [Paragraph("`CRON_SECRET`", table_cell), Paragraph("Recommended", table_cell), Paragraph("Random 32-character string to secure the `/api/cron/sync` endpoint.", table_cell)]
    ]
    t_env = Table(env_data, colWidths=[120, 70, 342])
    t_env.setStyle(TableStyle([
        ('BACKGROUND', (0,0), (-1,0), primary_color),
        ('GRID', (0,0), (-1,-1), 0.5, border_color),
        ('PADDING', (0,0), (-1,-1), 5),
        ('VALIGN', (0,0), (-1,-1), 'MIDDLE'),
    ]))
    story.append(t_env)
    story.append(Spacer(1, 6))
    story.append(Paragraph("4. Click <b>Deploy</b>. Vercel will install dependencies and launch your application instantly.", bullet_style))

    story.append(Paragraph("<b>Option B: Deploy via Vercel CLI</b>", h2_style))
    story.append(code_box("npm install -g vercel\nvercel login\nvercel --prod"))
    story.append(Spacer(1, 10))

    # Phase 4: Auto-Sync & Verification
    story.append(Paragraph("5. Phase 4: Scheduled Background Auto-Sync", h1_style))
    story.append(Paragraph(
        "Vercel Cron Jobs are automatically configured via <code>vercel.json</code> to poll exchange rates, Bitpanda, IBKR, and record net worth snapshots:",
        body_style
    ))
    story.append(code_box("{\n  \"crons\": [\n    {\n      \"path\": \"/api/cron/sync\",\n      \"schedule\": \"0 */6 * * *\"\n    }\n  ]\n}"))
    story.append(Spacer(1, 6))
    story.append(Paragraph(
        "• <b>Automated Execution</b>: Vercel triggers <code>GET /api/cron/sync</code> automatically every 6 hours.<br/>"
        "• <b>Security</b>: Vercel passes <code>Authorization: Bearer &lt;CRON_SECRET&gt;</code> automatically on every cron run.<br/>"
        "• <b>Manual Trigger</b>: You can still click 'Sync Now' in the web dashboard Settings view at any time.",
        body_style
    ))
    story.append(Spacer(1, 10))

    # Phase 5: Verification & Day-to-Day Operations
    story.append(Paragraph("6. Phase 5: Verification & Day-to-Day Operations", h1_style))
    story.append(Paragraph("• <b>Health Check</b>: Visit <code>https://&lt;your-app&gt;.vercel.app/health</code> &rarr; Returns <code>{\"status\":\"ok\"}</code>.", bullet_style))
    story.append(Paragraph("• <b>Live Dashboard</b>: Visit <code>https://&lt;your-app&gt;.vercel.app</code> to view holdings, dividends, and charts.", bullet_style))
    story.append(Paragraph("• <b>Dual-Mode Development</b>: You can still run locally anytime via <code>.\\run.bat</code>! Without `DATABASE_URL`, it uses local SQLite. With `DATABASE_URL` set, it connects directly to your live Supabase cloud database.", bullet_style))
    story.append(Spacer(1, 12))

    story.append(callout_box("You can now safely shut down your Google Cloud VM to avoid any compute charges or maintenance!", "SUCCESS:"))

    # Build PDF
    doc.build(story, canvasmaker=NumberedCanvas)

    # Copy to secondary paths if requested
    for sec_path in output_paths[1:]:
        import shutil
        shutil.copyfile(str(target_primary), str(sec_path))

if __name__ == "__main__":
    out1 = Path(r"c:\Users\Svenners\Documents\SvenInvest\Vercel_Supabase_Deployment_Guide.pdf")
    out2 = Path(r"c:\Users\Svenners\Documents\Vercel_Supabase_Deployment_Guide.pdf")
    create_pdf([out1, out2])
    print(f"Generated PDF at:\n  - {out1}\n  - {out2}")
