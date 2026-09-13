"""Generate ACM BCB 2026 A0 landscape poster for CLA."""

from __future__ import annotations

import os

from reportlab.lib import colors
from reportlab.lib.enums import TA_CENTER, TA_JUSTIFY
from reportlab.lib.pagesizes import A0, landscape
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import cm
from reportlab.platypus import Image, Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle


TEAL = colors.HexColor("#1D9E75")
CORAL = colors.HexColor("#D85A30")
SLATE = colors.HexColor("#444441")
AMBER = colors.HexColor("#BA7517")
LIGHT_TEAL = colors.HexColor("#E1F5EE")
LIGHT_GRAY = colors.HexColor("#F1EFE8")
WHITE = colors.white
BLACK = colors.HexColor("#2C2C2A")


def generate_poster(
    deg_summary: dict,
    auc: float,
    p_kw: float,
    h_stat: float,
    corr_df=None,
    output_dir: str = "outputs/poster",
):
    """Build the print-ready conference poster PDF."""
    try:
        os.makedirs(output_dir, exist_ok=True)
        out_path = f"{output_dir}/CLA_ACM_BCB_2026_poster.pdf"

        W, H = landscape(A0)
        doc = SimpleDocTemplate(
            out_path,
            pagesize=landscape(A0),
            leftMargin=1.5 * cm,
            rightMargin=1.5 * cm,
            topMargin=1.5 * cm,
            bottomMargin=1.5 * cm,
        )

        styles = getSampleStyleSheet()
        s_title = ParagraphStyle("PosterTitle", parent=styles["Title"], fontSize=36, textColor=WHITE, alignment=TA_CENTER, spaceAfter=4, leading=42)
        s_author = ParagraphStyle("PosterAuthor", parent=styles["Normal"], fontSize=18, textColor=LIGHT_TEAL, alignment=TA_CENTER, spaceAfter=2)
        s_section = ParagraphStyle("Section", parent=styles["Heading1"], fontSize=20, textColor=TEAL, spaceBefore=10, spaceAfter=4)
        s_body = ParagraphStyle("Body", parent=styles["Normal"], fontSize=14, leading=19, textColor=BLACK, alignment=TA_JUSTIFY, spaceAfter=4)
        s_bullet = ParagraphStyle("Bullet", parent=s_body, leftIndent=14, bulletIndent=0, spaceAfter=3)
        s_metric_label = ParagraphStyle("MetricLabel", parent=styles["Normal"], fontSize=13, textColor=SLATE, alignment=TA_CENTER)
        s_metric_value = ParagraphStyle("MetricValue", parent=styles["Normal"], fontSize=32, textColor=TEAL, alignment=TA_CENTER, fontName="Helvetica-Bold")

        n_sig = deg_summary.get("total_sig", "-")

        story = []
        header_table = Table([[Paragraph("CLA: Calabrian Longevity Agent", s_title)]], colWidths=[W - 3 * cm])
        header_table.setStyle(TableStyle([
            ("BACKGROUND", (0, 0), (-1, -1), TEAL),
            ("TOPPADDING", (0, 0), (-1, -1), 14),
            ("BOTTOMPADDING", (0, 0), (-1, -1), 8),
            ("LEFTPADDING", (0, 0), (-1, -1), 20),
            ("RIGHTPADDING", (0, 0), (-1, -1), 20),
        ]))
        sub_table = Table([[Paragraph("ACM BCB 2026 Poster Submission", s_author)]], colWidths=[W - 3 * cm])
        sub_table.setStyle(TableStyle([("BACKGROUND", (0, 0), (-1, -1), SLATE)]))
        story.extend([header_table, sub_table, Spacer(1, 0.4 * cm)])

        metrics = [
            (str(n_sig), "Differentially expressed genes"),
            (f"{auc:.3f}", "Cross-validated AUC (ILS)"),
            (f"{p_kw:.4f}", "Kruskal-Wallis p (alpha diversity)"),
            ("500+", "Longevity docs in RAG store"),
            ("0 bytes", "Data sent to cloud"),
        ]
        box_w = (W - 3 * cm) / len(metrics) - 0.3 * cm
        metrics_table = Table(
            [[
                Table(
                    [[Paragraph(v, s_metric_value)], [Paragraph(l, s_metric_label)]],
                    colWidths=[box_w],
                    style=TableStyle([
                        ("BACKGROUND", (0, 0), (-1, -1), LIGHT_TEAL),
                        ("BOX", (0, 0), (-1, -1), 0.5, TEAL),
                        ("TOPPADDING", (0, 0), (-1, -1), 8),
                        ("BOTTOMPADDING", (0, 0), (-1, -1), 8),
                        ("ALIGN", (0, 0), (-1, -1), "CENTER"),
                    ]),
                )
                for v, l in metrics
            ]],
            colWidths=[(W - 3 * cm) / len(metrics)] * len(metrics),
        )
        story.extend([metrics_table, Spacer(1, 0.5 * cm)])

        col_w = (W - 4 * cm) / 3

        def embed_fig(path: str, caption: str, width: float):
            items = []
            if os.path.exists(path):
                items.append(Image(path, width=width, height=width * 0.72))
            else:
                items.append(Paragraph(f"[Figure Placeholder] {caption}", s_body))
            items.append(Paragraph(f"<i>{caption}</i>", ParagraphStyle("cap", parent=s_body, fontSize=11, alignment=TA_CENTER, textColor=SLATE)))
            items.append(Spacer(1, 0.2 * cm))
            return items

        col1 = [Paragraph("Background & Methods", s_section)]
        col1.append(Paragraph("CLA integrates transcriptomics, microbiome, diet, and local RAG to support privacy-preserving longevity research.", s_body))
        for b in [
            "GEO GSE81089 PBMC transcriptomics",
            "Rampelli 2015 Italian microbiome cohort",
            "MDS synthetic cohort generation",
            "KEGG + PubMed local knowledge indexing",
        ]:
            col1.append(Paragraph(f"- {b}", s_bullet))

        fig_dir = "outputs/figures"
        col2 = [Paragraph("Results", s_section)]
        col2 += embed_fig(f"{fig_dir}/fig1_volcano_centenarian_vs_young.png", "Volcano plot: centenarian vs young", col_w - 0.5 * cm)
        col2 += embed_fig(f"{fig_dir}/fig3_alpha_diversity.png", "Alpha diversity across age groups", col_w - 0.5 * cm)

        col3 = [Paragraph("Agent & Conclusions", s_section)]
        col3 += embed_fig(f"{fig_dir}/fig7_cla_architecture.png", "CLA architecture", col_w - 0.5 * cm)
        col3 += embed_fig(f"{fig_dir}/fig6_ils_roc.png", f"ILS + ROC (AUC={auc:.3f})", col_w - 0.5 * cm)

        body_table = Table(
            [[
                Table([[c] for c in col1], colWidths=[col_w]),
                Table([[c] for c in col2], colWidths=[col_w]),
                Table([[c] for c in col3], colWidths=[col_w]),
            ]],
            colWidths=[col_w, col_w, col_w],
        )
        body_table.setStyle(TableStyle([("VALIGN", (0, 0), (-1, -1), "TOP")]))
        story.append(body_table)

        footer = Table([[Paragraph("Code & Data: github.com/[your-username]/calabrian-longevity-agent", ParagraphStyle("footer", parent=styles["Normal"], fontSize=11, textColor=WHITE, alignment=TA_CENTER))]], colWidths=[W - 3 * cm])
        footer.setStyle(TableStyle([("BACKGROUND", (0, 0), (-1, -1), SLATE)]))
        story.extend([Spacer(1, 0.3 * cm), footer])

        doc.build(story)
        print(f"[Poster] PDF generated: {out_path}")
        return out_path
    except Exception as exc:
        raise RuntimeError(f"Poster generation failed: {exc}") from exc


if __name__ == "__main__":
    generate_poster(deg_summary={}, auc=0.0, p_kw=1.0, h_stat=0.0)
