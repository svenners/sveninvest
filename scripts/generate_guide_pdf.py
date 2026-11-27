import os
import sys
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
            self.drawString(40, 755, "SvenInvest — Cloud Hosting & Operations Manual")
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

def build_pdf(output_path: str):
    doc = SimpleDocTemplate(
        output_path,
        pagesize=letter,
        leftMargin=40,
        rightMargin=40,
        topMargin=48,
        bottomMargin=48
    )

    styles = getSampleStyleSheet()

    # Custom styles
    title_style = ParagraphStyle(
        'DocTitle',
        parent=styles['Normal'],
        fontName='Helvetica-Bold',
        fontSize=24,
        leading=28,
        textColor=colors.HexColor("#0F172A")
    )

    subtitle_style = ParagraphStyle(
        'DocSubtitle',
        parent=styles['Normal'],
        fontName='Helvetica',
        fontSize=12,
        leading=16,
        textColor=colors.HexColor("#475569")
    )

    h1_style = ParagraphStyle(
        'Heading1_Custom',
        parent=styles['Heading1'],
        fontName='Helvetica-Bold',
        fontSize=15,
        leading=19,
        textColor=colors.HexColor("#1E3A8A"),
        spaceBefore=12,
        spaceAfter=6,
        keepWithNext=True
    )

    h2_style = ParagraphStyle(
        'Heading2_Custom',
        parent=styles['Heading2'],
        fontName='Helvetica-Bold',
        fontSize=11.5,
        leading=15,
        textColor=colors.HexColor("#0F766E"),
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
        textColor=colors.HexColor("#334155"),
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
        'Code_Custom',
        parent=styles['Normal'],
        fontName='Courier',
        fontSize=8.5,
        leading=11.5,
        textColor=colors.HexColor("#0F172A")
    )

    callout_style = ParagraphStyle(
        'Callout_Custom',
        parent=styles['Normal'],
        fontName='Helvetica',
        fontSize=9,
        leading=13,
        textColor=colors.HexColor("#1E293B")
    )

    def make_code_box(code_text: str):
        # Format code lines in table
        p = Paragraph(code_text.replace("\n", "<br/>").replace(" ", "&nbsp;"), code_style)
        t = Table([[p]], colWidths=[532])
        t.setStyle(TableStyle([
            ('BACKGROUND', (0,0), (-1,-1), colors.HexColor("#F8FAFC")),
            ('BOX', (0,0), (-1,-1), 0.75, colors.HexColor("#CBD5E1")),
            ('PADDING', (0,0), (-1,-1), 6),
            ('TOPPADDING', (0,0), (-1,-1), 5),
            ('BOTTOMPADDING', (0,0), (-1,-1), 5),
        ]))
        return t

    def make_callout(text: str, bg_color="#EFF6FF", border_color="#3B82F6", title="💡 NOTE"):
        content = f"<b>{title}</b><br/>{text}"
        p = Paragraph(content, callout_style)
        t = Table([[p]], colWidths=[532])
        t.setStyle(TableStyle([
            ('BACKGROUND', (0,0), (-1,-1), colors.HexColor(bg_color)),
            ('BOX', (0,0), (-1,-1), 1, colors.HexColor(border_color)),
            ('PADDING', (0,0), (-1,-1), 7),
        ]))
        return t

    story = []

    # Title Banner Table
    banner_data = [
        [Paragraph("SvenInvest 📈", title_style)],
        [Paragraph("Cloud Hosting & Operations Manual for Google Cloud VM", subtitle_style)],
        [Paragraph("<b>Author:</b> SvenInvest Development Team &nbsp;|&nbsp; <b>Target:</b> Google Cloud Always-Free e2-micro VM &nbsp;|&nbsp; <b>Updated:</b> October 2026", body_style)]
    ]
    banner_table = Table(banner_data, colWidths=[532])
    banner_table.setStyle(TableStyle([
        ('BACKGROUND', (0,0), (-1,-1), colors.HexColor("#F1F5F9")),
        ('BOX', (0,0), (-1,-1), 1, colors.HexColor("#CBD5E1")),
        ('PADDING', (0,0), (-1,-1), 10),
        ('BOTTOMPADDING', (0,-1), (-1,-1), 10),
    ]))
    story.append(banner_table)
    story.append(Spacer(1, 12))

    # SECTION 1
    story.append(Paragraph("1. Executive Summary & Architecture", h1_style))
    story.append(Paragraph(
        "<b>SvenInvest</b> is a privacy-first investment tracking application uniting <b>Bitpanda</b> (Crypto, Stocks, ETFs, Cash) and <b>Interactive Brokers (IBKR)</b> into a unified EUR reporting dashboard. It computes real-time net worth, multi-currency conversions (ECB), benchmark curves (S&amp;P 500, MSCI World, Bitcoin), and a 12-month dividend calendar.",
        body_style
    ))
    story.append(Paragraph(
        "<b>Server Footprint:</b> SvenInvest runs via Python 3.12 (FastAPI + Uvicorn) in an isolated Docker container consuming only <b>~60 MB of RAM</b>. It is ideal for Google Cloud's <b>e2-micro Always Free VM</b> (1 GB RAM, 30 GB SSD disk, $0.00/month forever).",
        body_style
    ))
    story.append(Spacer(1, 6))

    # SECTION 2
    story.append(Paragraph("2. Google Cloud VM Initial Setup", h1_style))
    story.append(Paragraph("To create the server at zero cost under Google Cloud's Free Tier:", body_style))
    story.append(Paragraph("• <b>VM Instance:</b> Go to Google Cloud Console → <i>Compute Engine</i> → <i>VM Instances</i> → <i>Create Instance</i>.", bullet_style))
    story.append(Paragraph("• <b>Machine Type:</b> Select <b>e2-micro</b> (2 vCPU, 1 GB memory).", bullet_style))
    story.append(Paragraph("• <b>Region:</b> Select <b>us-central1</b>, <b>us-east1</b>, or <b>us-west1</b> (qualifies for Free Tier).", bullet_style))
    story.append(Paragraph("• <b>Boot Disk:</b> Choose Debian 12 or Ubuntu 24.04 LTS (30 GB Standard persistent disk).", bullet_style))
    story.append(Paragraph("• <b>Firewall:</b> Check both <i>Allow HTTP traffic</i> and <i>Allow HTTPS traffic</i>.", bullet_style))
    story.append(Spacer(1, 6))

    # SECTION 3
    story.append(Paragraph("3. Installing Docker & Docker Compose on the VM", h1_style))
    story.append(Paragraph("Debian images on Google Cloud do not include Docker Compose in their default apt catalog. Run Docker's official 1-line installation script inside your SSH window:", body_style))
    story.append(make_code_box(
        "curl -fsSL https://get.docker.com | sudo sh\n"
        "sudo usermod -aG docker $USER\n"
        "newgrp docker"
    ))
    story.append(Spacer(1, 4))
    story.append(Paragraph("Verify the installation by running <code>docker compose version</code>.", body_style))
    story.append(Spacer(1, 6))

    # SECTION 4
    story.append(Paragraph("4. Uploading and Launching SvenInvest", h1_style))
    story.append(Paragraph("Your local project contains an automated bundling script. You do not need to push to GitHub.", body_style))
    story.append(Paragraph("<b>Step 1: Upload zip file via Browser</b>", h2_style))
    story.append(Paragraph("In the Google Cloud SSH browser terminal, click the <b>Gear icon ⚙️ (top right) → Upload file</b> and select <code>C:\\Users\\Svenners\\Documents\\sveninvest.zip</code>.", body_style))
    story.append(Paragraph("<b>Step 2: Unzip and Set Linux File Permissions</b>", h2_style))
    story.append(Paragraph("Zips created on Windows lack POSIX directory execution bits (+x). Run these commands on your VM:", body_style))
    story.append(make_code_box(
        "sudo apt update && sudo apt install -y unzip\n"
        "unzip -o sveninvest.zip -d sveninvest\n"
        "sudo chown -R $USER:$USER ~/sveninvest\n"
        "find ~/sveninvest -type d -exec chmod 755 {} +\n"
        "find ~/sveninvest -type f -exec chmod 644 {} +"
    ))
    story.append(Spacer(1, 4))
    story.append(Paragraph("<b>Step 3: Start Container</b>", h2_style))
    story.append(make_code_box(
        "cd ~/sveninvest\n"
        "docker compose up -d"
    ))
    story.append(Spacer(1, 10))

    # Page Break for clean layout
    story.append(PageBreak())

    # SECTION 5
    story.append(Paragraph("5. Accessing the Website & Fixing Common Connection Errors", h1_style))
    story.append(Paragraph(
        "Find your VM's <b>External IP</b> in Google Cloud Console (Compute Engine → VM Instances).",
        body_style
    ))
    story.append(Spacer(1, 4))
    
    story.append(Paragraph("Error: 'This site can't provide a secure connection'", h2_style))
    story.append(Paragraph(
        "Modern browsers automatically prepend <code>https://</code> when typing raw IP addresses. Because your container initially serves unencrypted <code>http://</code>, the TLS handshake fails.",
        body_style
    ))
    story.append(make_callout(
        "<b>Immediate Fix:</b> Explicitly type <code>http://</code> (without 's') in your browser address bar:<br/>"
        "<b>http://YOUR_VM_EXTERNAL_IP</b><br/>"
        "If Chrome continues forcing HTTPS, open an <b>Incognito window</b> or temporarily disable <i>Always use secure connections</i> under Chrome Security Settings.",
        bg_color="#FEF3C7",
        border_color="#F59E0B",
        title="⚠️ BROWSER HTTPS OVERRIDE"
    ))
    story.append(Spacer(1, 6))

    story.append(Paragraph("Port Mapping: Port 80 vs. Port 8000", h2_style))
    story.append(Paragraph(
        "By default, Google Cloud VPC firewalls block port 8000. Because you enabled <i>Allow HTTP traffic</i>, <b>Port 80 is already open</b>. In <code>docker-compose.yml</code>, ensure the port mapping is set to:",
        body_style
    ))
    story.append(make_code_box(
        "ports:\n"
        "  - \"80:8000\""
    ))
    story.append(Spacer(1, 6))

    # SECTION 6
    story.append(Paragraph("6. Updating the Website When Code Changes in Antigravity", h1_style))
    story.append(Paragraph(
        "When you add features, modify charts, or edit logic in Antigravity, follow this rapid 2-step update cycle:",
        body_style
    ))
    story.append(Paragraph("<b>Step 1: On your Computer (1-Click Package)</b>", h2_style))
    story.append(Paragraph("Double-click <code>package_update.bat</code> inside <code>C:\\Users\\Svenners\\Documents\\SvenInvest</code>. This automatically updates <code>sveninvest.zip</code> with your latest code.", body_style))
    story.append(Spacer(1, 2))
    story.append(Paragraph("<b>Step 2: On your Google VM (Upload &amp; Rebuild)</b>", h2_style))
    story.append(Paragraph("Upload <code>sveninvest.zip</code> via the SSH browser window and execute:", body_style))
    story.append(make_code_box(
        "unzip -o sveninvest.zip -d sveninvest\n"
        "cd ~/sveninvest && docker compose up -d --build"
    ))
    story.append(Spacer(1, 4))
    story.append(make_callout(
        "The <code>--build</code> flag instructs Docker to rebuild the image with the new code files.<br/>"
        "Because SQLite is mounted via <code>volumes: - ./data:/app/data</code>, <b>your portfolio holdings, Bitpanda API keys, and transaction history are completely safe and never erased</b> during container rebuilds.",
        bg_color="#ECFDF5",
        border_color="#10B981",
        title="🔒 DATA PERSISTENCE GUARANTEE"
    ))
    story.append(Spacer(1, 10))

    # SECTION 7
    story.append(Paragraph("7. Hosting Multiple Applications on the Same VM", h1_style))
    story.append(Paragraph(
        "<b>Yes, you can run other apps on this VM!</b> Because Docker isolates workloads, SvenInvest coexists cleanly with other tools (e.g. Uptime Kuma, Nextcloud, custom bots, or personal APIs).",
        body_style
    ))
    story.append(Paragraph("<b>Step 1: Add a 2 GB Swap File (Memory Cushion)</b>", h2_style))
    story.append(Paragraph(
        "Your e2-micro VM has 1 GB RAM. SvenInvest uses ~60 MB. To prevent Out-Of-Memory (OOM) errors when running multiple services, allocate a 2 GB swap file on your 30 GB SSD disk:",
        body_style
    ))
    story.append(make_code_box(
        "sudo fallocate -l 2G /swapfile && sudo chmod 600 /swapfile\n"
        "sudo mkswap /swapfile && sudo swapon /swapfile\n"
        "echo '/swapfile none swap sw 0 0' | sudo tee -a /etc/fstab"
    ))
    story.append(Spacer(1, 4))
    story.append(Paragraph("<b>Step 2: Directory &amp; Port Strategy</b>", h2_style))
    story.append(Paragraph(
        "Keep each application in its own directory with its own <code>docker-compose.yml</code>:<br/>"
        "• <code>~/sveninvest/</code> (Port 80 or 8000)<br/>"
        "• <code>~/second-app/</code> (Port 8080, 3000, etc.)<br/>"
        "To route custom domains with automated SSL (e.g., <code>invest.yourdomain.com</code> and <code>app2.yourdomain.com</code>), install <b>Caddy</b> via <code>sudo apt install -y caddy</code> using the provided <code>deploy/Caddyfile</code> template.",
        body_style
    ))
    story.append(Spacer(1, 10))

    # SECTION 8
    story.append(Paragraph("8. Operations &amp; Troubleshooting Cheat Sheet", h1_style))
    
    table_data = [
        [Paragraph("<b>Task</b>", body_style), Paragraph("<b>Command</b>", body_style)],
        [Paragraph("Check Container Status", body_style), Paragraph("<code>docker compose ps</code>", code_style)],
        [Paragraph("Live Logs Inspection", body_style), Paragraph("<code>docker compose logs -f</code>", code_style)],
        [Paragraph("Restart SvenInvest", body_style), Paragraph("<code>docker compose restart</code>", code_style)],
        [Paragraph("Stop Container", body_style), Paragraph("<code>docker compose down</code>", code_style)],
        [Paragraph("Backup Database", body_style), Paragraph("<code>cp ~/sveninvest/data/sveninvest.db ~/backup.db</code>", code_style)],
        [Paragraph("Local Health Check", body_style), Paragraph("<code>curl http://localhost:8000/health</code>", code_style)],
    ]
    t = Table(table_data, colWidths=[160, 372])
    t.setStyle(TableStyle([
        ('BACKGROUND', (0,0), (-1,0), colors.HexColor("#E2E8F0")),
        ('GRID', (0,0), (-1,-1), 0.5, colors.HexColor("#CBD5E1")),
        ('PADDING', (0,0), (-1,-1), 4),
        ('TOPPADDING', (0,0), (-1,-1), 4),
        ('BOTTOMPADDING', (0,0), (-1,-1), 4),
    ]))
    story.append(t)

    doc.build(story, canvasmaker=NumberedCanvas)
    print(f"Successfully generated PDF at: {output_path}")

if __name__ == "__main__":
    out = sys.argv[1] if len(sys.argv) > 1 else "SvenInvest_Cloud_Hosting_Guide.pdf"
    build_pdf(out)
