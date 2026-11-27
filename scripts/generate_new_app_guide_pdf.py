import os
import sys
from datetime import datetime
from reportlab.lib.pagesizes import letter
from reportlab.lib import colors
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
from reportlab.platypus import (
    SimpleDocTemplate, Paragraph, Spacer, Table, TableStyle, PageBreak, HRFlowable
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
            self.drawString(40, 755, "Universal Cloud Deployment Guide — Deploying New Apps on Google Cloud VM")
            self.setStrokeColor(colors.HexColor("#E2E8F0"))
            self.setLineWidth(0.5)
            self.line(40, 748, 572, 748)

        # Footer
        self.setStrokeColor(colors.HexColor("#E2E8F0"))
        self.setLineWidth(0.5)
        self.line(40, 42, 572, 42)
        
        self.drawString(40, 30, f"Reusable Template for Svenners • {datetime.now().strftime('%B %Y')}")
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

    title_style = ParagraphStyle(
        'DocTitle',
        parent=styles['Normal'],
        fontName='Helvetica-Bold',
        fontSize=22,
        leading=26,
        textColor=colors.HexColor("#0F172A")
    )

    subtitle_style = ParagraphStyle(
        'DocSubtitle',
        parent=styles['Normal'],
        fontName='Helvetica',
        fontSize=11.5,
        leading=15.5,
        textColor=colors.HexColor("#475569")
    )

    h1_style = ParagraphStyle(
        'Heading1_Custom',
        parent=styles['Heading1'],
        fontName='Helvetica-Bold',
        fontSize=14,
        leading=18,
        textColor=colors.HexColor("#1E3A8A"),
        spaceBefore=11,
        spaceAfter=5,
        keepWithNext=True
    )

    h2_style = ParagraphStyle(
        'Heading2_Custom',
        parent=styles['Heading2'],
        fontName='Helvetica-Bold',
        fontSize=11,
        leading=14.5,
        textColor=colors.HexColor("#0F766E"),
        spaceBefore=7,
        spaceAfter=3,
        keepWithNext=True
    )

    body_style = ParagraphStyle(
        'Body_Custom',
        parent=styles['Normal'],
        fontName='Helvetica',
        fontSize=9,
        leading=13,
        textColor=colors.HexColor("#334155"),
        spaceAfter=4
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
        fontSize=8,
        leading=11,
        textColor=colors.HexColor("#0F172A")
    )

    callout_style = ParagraphStyle(
        'Callout_Custom',
        parent=styles['Normal'],
        fontName='Helvetica',
        fontSize=8.5,
        leading=12,
        textColor=colors.HexColor("#1E293B")
    )

    def make_code_box(code_text: str):
        p = Paragraph(code_text.replace("\n", "<br/>").replace(" ", "&nbsp;"), code_style)
        t = Table([[p]], colWidths=[532])
        t.setStyle(TableStyle([
            ('BACKGROUND', (0,0), (-1,-1), colors.HexColor("#F8FAFC")),
            ('BOX', (0,0), (-1,-1), 0.75, colors.HexColor("#CBD5E1")),
            ('PADDING', (0,0), (-1,-1), 5),
            ('TOPPADDING', (0,0), (-1,-1), 4),
            ('BOTTOMPADDING', (0,0), (-1,-1), 4),
        ]))
        return t

    def make_callout(text: str, bg_color="#EFF6FF", border_color="#3B82F6", title="💡 NOTE"):
        content = f"<b>{title}</b><br/>{text}"
        p = Paragraph(content, callout_style)
        t = Table([[p]], colWidths=[532])
        t.setStyle(TableStyle([
            ('BACKGROUND', (0,0), (-1,-1), colors.HexColor(bg_color)),
            ('BOX', (0,0), (-1,-1), 1, colors.HexColor(border_color)),
            ('PADDING', (0,0), (-1,-1), 6),
        ]))
        return t

    story = []

    # Title Banner
    banner_data = [
        [Paragraph("Universal Cloud Deployment Blueprint 🚀", title_style)],
        [Paragraph("Step-by-Step Guide for Hosting Any New Application on Your Cloud VM", subtitle_style)],
        [Paragraph("<b>Target:</b> Multi-App Cloud Deployment &nbsp;|&nbsp; <b>Stack:</b> Docker, Compose, Caddy / Nginx &nbsp;|&nbsp; <b>Version:</b> 2.0", body_style)]
    ]
    banner_table = Table(banner_data, colWidths=[532])
    banner_table.setStyle(TableStyle([
        ('BACKGROUND', (0,0), (-1,-1), colors.HexColor("#F1F5F9")),
        ('BOX', (0,0), (-1,-1), 1, colors.HexColor("#CBD5E1")),
        ('PADDING', (0,0), (-1,-1), 9),
    ]))
    story.append(banner_table)
    story.append(Spacer(1, 10))

    # SECTION 1: Architecture
    story.append(Paragraph("1. Multi-App Architecture on a Single Server", h1_style))
    story.append(Paragraph(
        "By utilizing Docker containers, your Google Cloud VM can easily host <b>multiple distinct applications side-by-side</b> without software conflicts, version mismatches, or system crashes. Each application runs in its own private sandbox with its own database, runtime, and dependencies.",
        body_style
    ))
    story.append(make_code_box(
        "/home/svenners/\n"
        "├── sveninvest/          <-- App 1: Investment Tracker (Port 8000)\n"
        "│   ├── docker-compose.yml\n"
        "│   └── data/            (Persistent volume)\n"
        "└── new-app/             <-- App 2: Your New Application (Port 8080 or 3000)\n"
        "    ├── docker-compose.yml\n"
        "    ├── Dockerfile\n"
        "    └── data/            (Persistent volume)"
    ))
    story.append(Spacer(1, 6))

    # SECTION 2: Memory Safeguard
    story.append(Paragraph("2. Critical Prerequisite: 2 GB Swap File (Memory Safeguard)", h1_style))
    story.append(Paragraph(
        "Google Cloud's free <code>e2-micro</code> instance provides 1 GB of physical RAM. Running multiple applications simultaneously could trigger Out-Of-Memory (OOM) kills during traffic spikes. If not already configured, activate a 2 GB swap file on your 30 GB SSD disk:",
        body_style
    ))
    story.append(make_code_box(
        "sudo fallocate -l 2G /swapfile && sudo chmod 600 /swapfile\n"
        "sudo mkswap /swapfile && sudo swapon /swapfile\n"
        "echo '/swapfile none swap sw 0 0' | sudo tee -a /etc/fstab"
    ))
    story.append(Spacer(1, 4))
    story.append(Paragraph("Verify with <code>free -h</code>. You will now see 1 GB RAM + 2 GB Swap available.", body_style))
    story.append(Spacer(1, 6))

    # SECTION 3: Standard Dockerfile Template
    story.append(Paragraph("3. Universal Dockerfile Templates for Any New App", h1_style))
    story.append(Paragraph("Depending on what language or framework your new application uses, place one of these <code>Dockerfile</code> files in your new project folder:", body_style))
    
    story.append(Paragraph("A. Python App (FastAPI, Flask, Django, Scripts)", h2_style))
    story.append(make_code_box(
        "FROM python:3.12-slim\n"
        "ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1\n"
        "WORKDIR /app\n"
        "COPY requirements.txt .\n"
        "RUN pip install --no-cache-dir -r requirements.txt\n"
        "COPY . .\n"
        "EXPOSE 8080\n"
        "CMD [\"uvicorn\", \"main:app\", \"--host\", \"0.0.0.0\", \"--port\", \"8080\"]"
    ))
    story.append(Spacer(1, 3))

    story.append(Paragraph("B. Node.js App (Express, Next.js, React backend)", h2_style))
    story.append(make_code_box(
        "FROM node:20-alpine\n"
        "WORKDIR /app\n"
        "COPY package*.json ./\n"
        "RUN npm install --production\n"
        "COPY . .\n"
        "EXPOSE 3000\n"
        "CMD [\"npm\", \"start\"]"
    ))
    story.append(Spacer(1, 6))

    # Page Break for clean layout
    story.append(PageBreak())

    # SECTION 4: docker-compose.yml
    story.append(Paragraph("4. Universal docker-compose.yml Template", h1_style))
    story.append(Paragraph(
        "Create a <code>docker-compose.yml</code> file inside your new application's folder. Choose a host port that does <b>not</b> conflict with existing apps (e.g. use <code>8080</code>, <code>3000</code>, or <code>5000</code>):",
        body_style
    ))
    story.append(make_code_box(
        "services:\n"
        "  my-new-app:\n"
        "    build: .\n"
        "    container_name: my-new-app\n"
        "    restart: unless-stopped\n"
        "    ports:\n"
        "      - \"8080:8080\"        # Change left number if 8080 is already taken\n"
        "    volumes:\n"
        "      - ./data:/app/data     # Mounts local folder so database persists\n"
        "    environment:\n"
        "      - NODE_ENV=production\n"
        "      - PORT=8080"
    ))
    story.append(Spacer(1, 6))

    # SECTION 5: Step-by-Step Deployment
    story.append(Paragraph("5. Step-by-Step Deployment to Your VM", h1_style))
    story.append(Paragraph("Follow this simple 4-step deployment cycle for any new application:", body_style))
    
    story.append(Paragraph("Step 1: Package Your New App Locally", h2_style))
    story.append(Paragraph("On your local computer, zip your application folder (excluding <code>.venv</code>, <code>node_modules</code>, and temporary caches) into <code>new_app.zip</code>.", body_style))
    
    story.append(Paragraph("Step 2: Upload to VM", h2_style))
    story.append(Paragraph("In your Google Cloud SSH browser window, click the <b>Gear icon ⚙️ → Upload file</b> and select <code>new_app.zip</code>.", body_style))

    story.append(Paragraph("Step 3: Unpack & Set Linux Permissions", h2_style))
    story.append(make_code_box(
        "mkdir -p ~/new-app\n"
        "unzip -o new_app.zip -d ~/new-app\n"
        "sudo chown -R $USER:$USER ~/new-app\n"
        "find ~/new-app -type d -exec chmod 755 {} +\n"
        "find ~/new-app -type f -exec chmod 644 {} +"
    ))

    story.append(Paragraph("Step 4: Launch Container", h2_style))
    story.append(make_code_box(
        "cd ~/new-app\n"
        "docker compose up -d --build"
    ))
    story.append(Spacer(1, 6))

    # SECTION 6: Firewall
    story.append(Paragraph("6. Google Cloud Firewall for New Ports", h1_style))
    story.append(Paragraph(
        "If your new application runs on a new port (like <code>8080</code> or <code>3000</code>), Google Cloud will block incoming web traffic until you add a firewall rule:",
        body_style
    ))
    story.append(Paragraph("1. In Google Cloud Console, search for <b>Firewall</b> in the top search bar.", bullet_style))
    story.append(Paragraph("2. Click <b>+ Create Firewall Rule</b>.", bullet_style))
    story.append(Paragraph("3. <b>Name:</b> <code>allow-app-8080</code> &nbsp;|&nbsp; <b>Targets:</b> <i>All instances in the network</i>.", bullet_style))
    story.append(Paragraph("4. <b>Source IPv4 ranges:</b> <code>0.0.0.0/0</code> &nbsp;|&nbsp; <b>TCP:</b> enter <code>8080</code>.", bullet_style))
    story.append(Paragraph("5. Click <b>Create</b>. Your new app is now accessible at <code>http://YOUR_VM_IP:8080</code>.", bullet_style))
    story.append(Spacer(1, 6))

    # SECTION 7: Routing Multiple Apps via Caddy
    story.append(Paragraph("7. Professional Setup: Single Server, Multiple Domains & Free SSL", h1_style))
    story.append(Paragraph(
        "Instead of remembering port numbers, install <b>Caddy Reverse Proxy</b> to route multiple subdomains with automatic, free HTTPS certificates (Let's Encrypt):",
        body_style
    ))
    story.append(make_code_box(
        "# File: /etc/caddy/Caddyfile\n\n"
        "invest.yourdomain.com {\n"
        "    reverse_proxy 127.0.0.1:8000     # SvenInvest\n"
        "}\n\n"
        "myotherapp.yourdomain.com {\n"
        "    reverse_proxy 127.0.0.1:8080     # New Application\n"
        "}"
    ))
    story.append(Spacer(1, 4))
    story.append(Paragraph("Apply changes instantly with: <code>sudo systemctl reload caddy</code>.", body_style))
    story.append(Spacer(1, 6))

    # SECTION 8: Cheat Sheet
    story.append(Paragraph("8. Multi-Container Management Cheat Sheet", h1_style))
    table_data = [
        [Paragraph("<b>Command</b>", body_style), Paragraph("<b>Description</b>", body_style)],
        [Paragraph("<code>docker ps</code>", code_style), Paragraph("List all active containers, their ports, and uptime.", body_style)],
        [Paragraph("<code>docker stats</code>", code_style), Paragraph("Live CPU and RAM usage monitor for every running app.", body_style)],
        [Paragraph("<code>docker compose restart</code>", code_style), Paragraph("Restart the specific app in the current directory.", body_style)],
        [Paragraph("<code>docker compose logs -f</code>", code_style), Paragraph("Stream live logs/errors for the app in current folder.", body_style)],
        [Paragraph("<code>docker system prune -f</code>", code_style), Paragraph("Clean up unused temporary images to free up SSD space.", body_style)],
    ]
    t = Table(table_data, colWidths=[180, 352])
    t.setStyle(TableStyle([
        ('BACKGROUND', (0,0), (-1,0), colors.HexColor("#E2E8F0")),
        ('GRID', (0,0), (-1,-1), 0.5, colors.HexColor("#CBD5E1")),
        ('PADDING', (0,0), (-1,-1), 4),
        ('TOPPADDING', (0,0), (-1,-1), 4),
        ('BOTTOMPADDING', (0,0), (-1,-1), 4),
    ]))
    story.append(t)

    doc.build(story, canvasmaker=NumberedCanvas)
    print(f"Successfully generated New App Guide PDF at: {output_path}")

if __name__ == "__main__":
    out = sys.argv[1] if len(sys.argv) > 1 else "New_App_Cloud_Hosting_Guide.pdf"
    build_pdf(out)
