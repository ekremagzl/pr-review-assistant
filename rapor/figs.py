import sys
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.patches import FancyBboxPatch, FancyArrowPatch

OUT = sys.argv[1]
plt.rcParams.update({"font.family": "Times New Roman", "font.size": 11})
INK, INK2, GRID = "#222222", "#555555", "#e4e4e4"
C1, C2 = "#257de0", "#f47230"

# ---------------- Şekil 2: RAG etkisi (iki küçük grafik, her biri kendi ekseniyle)
fig, axes = plt.subplots(1, 2, figsize=(7.2, 3.1), dpi=200)
panels = [("Bölüm 2: bulunan bağlam hatası (30 içinde)", [7, 8], [28, 16], 30, "{:.0f}"),
          ("Bölüm 3: gerçek PR'larda F1", [0.562, 0.364], [0.800, 0.345], 1.0, "{:.2f}")]
models = ["Gemini (API)", "gpt-oss:20b (yerel)"]
w = 0.34
for ax, (title, a, b, top, fmt) in zip(axes, panels):
    xs = range(len(models))
    for off, vals, col, lab in [(-w / 2 - 0.01, a, C1, "RAG'sız"), (w / 2 + 0.01, b, C2, "RAG'lı")]:
        bars = ax.bar([x + off for x in xs], vals, w, color=col, label=lab, zorder=3)
        for r, v in zip(bars, vals):
            ax.text(r.get_x() + r.get_width() / 2, v + top * 0.015, fmt.format(v).replace(".", ","),
                    ha="center", va="bottom", fontsize=10, color=INK)
    ax.set_xticks(list(xs)); ax.set_xticklabels(models, color=INK)
    ax.set_ylim(0, top * 1.12); ax.set_title(title, fontsize=11, color=INK)
    ax.yaxis.grid(True, color=GRID, zorder=0); ax.set_axisbelow(True)
    for s in ("top", "right", "left"): ax.spines[s].set_visible(False)
    ax.spines["bottom"].set_color("#999999"); ax.tick_params(colors=INK2, length=0)
    if top == 1.0:
        ax.set_yticks([0, .2, .4, .6, .8, 1.0]); ax.set_yticklabels(["0", "0,2", "0,4", "0,6", "0,8", "1"])
axes[0].legend(frameon=False, loc="upper right", fontsize=10)
fig.tight_layout()
fig.savefig(OUT + "/sekil_rag.png", facecolor="white"); plt.close(fig)

# ---------------- Şekil 1: mimari
fig, ax = plt.subplots(figsize=(7.4, 4.6), dpi=200)
ax.set_xlim(0, 100); ax.set_ylim(0, 65); ax.axis("off")
def box(x, y, w, h, title, sub="", fill="#ffffff", edge="#444444", bold=True, tdy=1.6, sdy=-2.0):
    ax.add_patch(FancyBboxPatch((x, y), w, h, boxstyle="round,pad=0.4,rounding_size=1.2", fc=fill, ec=edge, lw=1.1))
    ax.text(x + w / 2, y + h / 2 + (tdy if sub else 0), title, ha="center", va="center", fontsize=10.5,
            fontweight="bold" if bold else "normal", color=INK)
    if sub: ax.text(x + w / 2, y + h / 2 + sdy, sub, ha="center", va="center", fontsize=8.6, color=INK2)
def arrow(p, q, text="", dy=1.4, style="-|>"):
    ax.add_patch(FancyArrowPatch(p, q, arrowstyle=style, mutation_scale=11, color="#444444", lw=1.0))
    if text: ax.text((p[0] + q[0]) / 2, (p[1] + q[1]) / 2 + dy, text, ha="center", fontsize=8.4, color=INK2)
# sunucu çerçevesi
ax.add_patch(FancyBboxPatch((22, 2), 76, 53, boxstyle="round,pad=0.3,rounding_size=1.5", fc="#f6f8fb", ec="#9db7d8", lw=1, ls="--"))
ax.text(96.5, 3.2, "AWS EC2 (g4dn.xlarge, NVIDIA T4) · Docker Compose", ha="right", fontsize=9, color="#1757ac", fontweight="bold")
box(1, 38, 17, 10, "GitHub", "Pull Request")
box(1, 6, 17, 10, "Gemini API", "isteğe bağlı (Y1/Y2)")
box(26, 38, 18, 10, "Caddy", "HTTPS (Let's Encrypt)")
box(50, 34, 26, 18, "Bot (FastAPI)", "webhook · inceleme motoru\nRAG (tree-sitter) · doğrulama\npanel API", tdy=5.0, sdy=-2.6)
box(81, 38, 15, 10, "Web paneli", "React + Vite")
box(30, 8, 24, 14, "PostgreSQL + pgvector", "RAG indeksi\ninceleme geçmişi")
box(62, 8, 26, 14, "Ollama (GPU)", "gpt-oss:20b (Y3/Y4)\nnomic-embed-text")
arrow((18, 44), (26, 44), "webhook")
arrow((44, 43), (50, 43))
arrow((76, 43), (81, 43))
ax.add_patch(FancyArrowPatch((63, 52.4), (9.5, 48.4), arrowstyle="-|>", mutation_scale=11, color="#444444", lw=1.0,
                             connectionstyle="arc3,rad=0.28"))
ax.text(30, 60.6, "diff çekme, yorum yazma (GitHub API)", ha="center", fontsize=8.4, color=INK2)
arrow((56, 34), (44, 22), style="<|-|>")
arrow((70, 34), (74, 22), style="<|-|>")
arrow((51, 36), (16, 16), style="-|>")
ax.text(11.5, 27, "LLM_PROVIDER\n=gemini", ha="center", fontsize=8.2, color=INK2)
fig.tight_layout(pad=0.2)
fig.savefig(OUT + "/sekil_mimari.png", facecolor="white"); plt.close(fig)
print("ok")
