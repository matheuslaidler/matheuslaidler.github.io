"""Capas dos posts (1200x630) com a identidade do Acervo de TI.

A fórmula é a mesma das capas que já estão em assets/img/covers/ (recuperada do gerador antigo):
fundo escuro em gradiente + brilho ciano no canto, grade fraquinha, barra ciano de 16 px à esquerda,
sobretítulo em caixa alta, etiqueta (badge) no canto de cima, título branco (trecho em <b> fica ciano),
gancho em ciano claro, ícone de traço gigante e apagado no canto de baixo e o rodapé do blog.

Renderiza com o Chrome ou o Edge em modo headless (não precisa instalar nada além do navegador).
As fontes (DejaVu Sans) vão junto, em fontes/, então a capa sai igual em qualquer PC.

Uso (de qualquer pasta):
  python tools/capas/capas.py nasa-open-redirect        # gera a(s) capa(s) pelo slug do capas.json
  python tools/capas/capas.py --lista                   # lista os slugs e quais já têm PNG
  python tools/capas/capas.py --faltando                # gera só as que ainda não existem
  python tools/capas/capas.py slug --html               # só grava o HTML (pra abrir no navegador e ajustar)
  python tools/capas/capas.py slug --forcar             # sobrescreve a capa existente (cuidado: capa publicada)

Capa nova = uma entrada nova no capas.json (veja o "_template"). Campos:
  slug    nome do arquivo (assets/img/covers/<slug>.png) = o `image:` do post
  title   título; <br> quebra a linha, <b>trecho</b> fica ciano
  hook    uma linha de gancho (cabe ~2 linhas)
  icon    um dos ICONES abaixo
  badge   etiqueta do canto (vazio = sem)
  kicker  sobretítulo, ex.: "ACERVO DE TI · BUG BOUNTY", "ACERVO DE TI · CTF"
  size    (opcional) tamanho do título em px; sem ele, sai pelo tamanho do texto (title_size)
  accent  (opcional) cor de destaque; padrão #73ffe8
"""
import argparse
import html
import json
import os
import shutil
import struct
import subprocess
import sys
import tempfile
from pathlib import Path

AQUI = Path(__file__).resolve().parent
REPO = AQUI.parent.parent
SAIDA_PADRAO = REPO / "assets" / "img" / "covers"
DADOS = AQUI / "capas.json"
FONTES = AQUI / "fontes"
W, H = 1200, 630

# ícones de traço (viewBox 100x100, stroke="currentColor")
ICONES = {
    "shield": '<path d="M50 8 L84 20 V46 C84 70 68 86 50 92 C32 86 16 70 16 46 V20 Z"/><path d="M37 50 l9 9 18-20" stroke-width="5"/>',
    "bug": '<ellipse cx="50" cy="58" rx="20" ry="24"/><path d="M50 34 v-10 M40 30 l-6-8 M60 30 l6-8"/><circle cx="50" cy="30" r="8"/><path d="M30 50 h-14 M30 64 h-16 M30 78 l-12 8 M70 50 h14 M70 64 h16 M70 78 l12 8 M50 38 v44"/>',
    "code": '<path d="M34 28 L14 50 L34 72"/><path d="M66 28 L86 50 L66 72"/><path d="M58 22 L42 78"/>',
    "db": '<ellipse cx="50" cy="24" rx="28" ry="11"/><path d="M22 24 V50 C22 56 34 61 50 61 C66 61 78 56 78 50 V24"/><path d="M22 50 V74 C22 80 34 85 50 85 C66 85 78 80 78 74 V50"/>',
    "server": '<rect x="20" y="16" width="44" height="22" rx="3"/><rect x="20" y="44" width="44" height="22" rx="3"/><circle cx="31" cy="27" r="2.6" fill="currentColor"/><circle cx="31" cy="55" r="2.6" fill="currentColor"/><path d="M62 76 H88 M78 66 l10 10 -10 10" stroke-width="5"/>',
    "terminal": '<rect x="14" y="20" width="72" height="60" rx="5"/><path d="M28 42 l12 10 -12 10" stroke-width="5"/><path d="M52 64 h22" stroke-width="5"/>',
    "key": '<circle cx="34" cy="50" r="18"/><path d="M50 50 H88 M74 50 V66 M88 50 V64"/><circle cx="34" cy="50" r="5" fill="currentColor"/>',
    "radar": '<circle cx="50" cy="50" r="36"/><circle cx="50" cy="50" r="22"/><circle cx="50" cy="50" r="4" fill="currentColor"/><path d="M50 50 L82 32" stroke-width="5"/>',
    "cloud": '<path d="M30 70 a18 18 0 0 1 2-35 a24 24 0 0 1 45 6 a15 15 0 0 1 -3 29 Z"/><path d="M44 60 l8 8 M52 60 l-8 8" stroke-width="4"/>',
    "braces": '<path d="M40 22 c-10 0 -10 10 -10 14 c0 8 -8 8 -8 8 c8 0 8 0 8 8 c0 14 0 14 10 14"/><path d="M60 22 c10 0 10 10 10 14 c0 8 8 8 8 8 c-8 0 -8 0 -8 8 c0 14 0 14 -10 14"/>',
    "phone": '<rect x="30" y="12" width="40" height="76" rx="7"/><path d="M44 78 h12" stroke-width="5"/>',
    "doc": '<path d="M28 14 H62 L78 30 V86 H28 Z"/><path d="M62 14 V30 H78"/><path d="M38 46 h30 M38 58 h30 M38 70 h20" stroke-width="4"/>',
    "chain": '<path d="M40 40 l-12 12 a12 12 0 0 0 17 17 l8 -8"/><path d="M60 60 l12 -12 a12 12 0 0 0 -17 -17 l-8 8"/><path d="M30 30 l-8 -8 M70 70 l8 8" stroke-width="4"/>',
    "clock": '<circle cx="50" cy="52" r="34"/><path d="M50 32 V52 L66 62" stroke-width="5"/><path d="M40 14 h20" stroke-width="5"/>',
    "redirect": '<path d="M20 64 h36 a16 16 0 0 0 0 -32 H34"/><path d="M44 22 l-12 10 12 10" stroke-width="5"/>',
    "xml": '<path d="M30 30 L14 50 L30 70 M70 30 L86 50 L70 70" stroke-width="5"/><path d="M44 44 h12 v12 h-12 Z"/>',
    "flask": '<path d="M42 16 v22 L24 76 a6 6 0 0 0 6 9 h40 a6 6 0 0 0 6 -9 L58 38 V16"/><path d="M38 16 h24 M34 60 h32" stroke-width="4"/>',
    "lock": '<rect x="24" y="44" width="52" height="40" rx="6"/><path d="M34 44 V32 a16 16 0 0 1 32 0 V44"/><circle cx="50" cy="62" r="5" fill="currentColor"/>',
    "flag": '<path d="M30 12 V88" stroke-width="5"/><path d="M30 18 H74 L63 33 L74 48 H30 Z"/>',
    "wifi": '<path d="M16 42 a48 48 0 0 1 68 0"/><path d="M28 55 a30 30 0 0 1 44 0"/><path d="M39 67 a14 14 0 0 1 22 0"/><circle cx="50" cy="78" r="4.5" fill="currentColor"/>',
    "cube": '<path d="M50 14 L82 32 V68 L50 86 L18 68 V32 Z"/><path d="M18 32 L50 50 L82 32 M50 50 V86"/>',
    "globe": '<circle cx="50" cy="50" r="36"/><path d="M14 50 H86"/><path d="M50 14 C32 30 32 70 50 86 C68 70 68 30 50 14"/>',
    "layers": '<path d="M50 16 L84 34 L50 52 L16 34 Z"/><path d="M16 50 L50 68 L84 50 M16 66 L50 84 L84 66"/>',
    # novos (mesmo traço)
    "foguete": '<path d="M50 10 C63 22 68 40 66 64 H34 C32 40 37 22 50 10 Z"/><circle cx="50" cy="38" r="7"/><path d="M34 50 L22 64 V76 L34 68 M66 50 L78 64 V76 L66 68"/><path d="M43 72 L50 88 L57 72" stroke-width="4"/>',
}


def title_size(t: str) -> int:
    """Tamanho do título pelo comprimento (conta as tags <b>, como o gerador original)."""
    n = len(t.replace("<br>", "").replace("&amp;", "&"))
    if n <= 16:
        return 74
    if n <= 26:
        return 64
    if n <= 38:
        return 55
    if n <= 52:
        return 47
    if n <= 66:
        return 40
    return 35


def capa_html(c: dict, fontes: Path = FONTES) -> str:
    # Igual às capas publicadas: o motor antigo (WeasyPrint) não desenhava a grade do CSS original
    # e pintava o ícone de preto a 12% (sombra escura). Aqui o resultado é reproduzido de propósito,
    # pra capa nova combinar com as que já estão no ar.
    icon = ICONES.get(c.get("icon"), ICONES["bug"])
    ts = c.get("size") or title_size(c["title"])
    a = c.get("accent", "#73ffe8")
    hook = c.get("hook", "")
    hook_html = f'<div class="hook">{html.escape(hook)}</div>' if hook else ""
    badge = c.get("badge", "")
    badge_html = f'<div class="badge">{html.escape(badge)}</div>' if badge else ""
    reg, bold = (fontes / "DejaVuSans.ttf").as_uri(), (fontes / "DejaVuSans-Bold.ttf").as_uri()
    return f"""<!DOCTYPE html><html><head><meta charset="utf-8"><style>
@font-face {{ font-family:'DejaVu Sans'; src:url('{reg}'); font-weight:100 600; }}
@font-face {{ font-family:'DejaVu Sans'; src:url('{bold}'); font-weight:700 900; }}
@page {{ size: 1200px 630px; margin:0; }}
* {{ margin:0; padding:0; box-sizing:border-box; }}
html,body {{ width:1200px; height:630px; }}
.cover {{ width:1200px; height:630px; position:relative; overflow:hidden;
  font-family:'DejaVu Sans',sans-serif; color:#e9e9ee;
  background:
    radial-gradient(circle at 84% 16%, {a}22, transparent 42%),
    linear-gradient(155deg,#0e0e12 0%, #14141a 55%, #0b1a17 100%);
  border-left:16px solid {a}; padding:62px 70px; }}
.wm {{ position:absolute; right:-26px; bottom:-46px; width:380px; height:380px;
  color:#000; opacity:.12; }}
.wm svg {{ width:100%; height:100%; }}
.kicker {{ color:{a}; letter-spacing:4px; font-size:21px; text-transform:uppercase; font-weight:700; position:relative; }}
.title {{ color:#fff; font-size:{ts}px; font-weight:800; line-height:1.05; margin-top:22px;
  letter-spacing:-1px; position:relative; max-width:920px; }}
.title b {{ color:{a}; }}
.hook {{ color:#a9efe0; font-size:26px; margin-top:24px; max-width:780px; line-height:1.32; position:relative; }}
.foot {{ position:absolute; left:70px; bottom:46px; color:#8a8a95; font-size:19px; }}
.foot b {{ color:{a}; font-weight:700; }}
.badge {{ position:absolute; right:64px; top:58px; color:{a}; font-size:17px; font-weight:700;
  border:1.5px solid {a}66; padding:7px 16px; border-radius:22px; letter-spacing:1px; }}
</style></head><body>
<div class="cover">
  <div class="wm"><svg viewBox="0 0 100 100" fill="none" stroke="currentColor" stroke-width="4"
     stroke-linecap="round" stroke-linejoin="round">{icon}</svg></div>
  {badge_html}
  <div class="kicker">{html.escape(c.get("kicker", "ACERVO DE TI"))}</div>
  <div class="title">{c["title"]}</div>
  {hook_html}
  <div class="foot">matheuslaidler.github.io &nbsp;·&nbsp; <b>Let's Hack the World!</b></div>
</div></body></html>"""


def achar_navegador(dado: str | None) -> str:
    cands = [dado, os.environ.get("CHROME")]
    pf = [os.environ.get(k) for k in ("PROGRAMFILES", "PROGRAMFILES(X86)", "LOCALAPPDATA")]
    for base in filter(None, pf):
        cands += [rf"{base}\Google\Chrome\Application\chrome.exe", rf"{base}\Microsoft\Edge\Application\msedge.exe",
                  rf"{base}\Chromium\Application\chrome.exe"]
    cands += ["/Applications/Google Chrome.app/Contents/MacOS/Google Chrome",
              "/Applications/Microsoft Edge.app/Contents/MacOS/Microsoft Edge"]
    cands += [shutil.which(n) for n in ("google-chrome", "google-chrome-stable", "chromium", "chromium-browser",
                                         "microsoft-edge", "chrome", "msedge")]
    for c in filter(None, cands):
        if Path(c).exists():
            return c
    sys.exit("Não achei Chrome/Edge/Chromium. Passe --chrome <caminho> ou defina a variável CHROME.")


def tamanho_png(p: Path) -> tuple[int, int]:
    with open(p, "rb") as f:
        cab = f.read(24)
    return struct.unpack(">II", cab[16:24])


def renderizar(c: dict, destino: Path, navegador: str) -> None:
    with tempfile.TemporaryDirectory() as td:
        pag = Path(td) / "capa.html"
        pag.write_text(capa_html(c), encoding="utf-8")
        out = Path(td) / "capa.png"
        cmd = [navegador, "--headless=new", "--disable-gpu", "--hide-scrollbars", "--force-device-scale-factor=1",
               "--allow-file-access-from-files", f"--user-data-dir={Path(td) / 'perfil'}",
               f"--window-size={W},{H}", "--virtual-time-budget=3000", f"--screenshot={out}", pag.as_uri()]
        subprocess.run(cmd, check=True, capture_output=True, timeout=120)
        if not out.exists():
            sys.exit(f"{c['slug']}: o navegador não gerou o PNG")
        if tamanho_png(out) != (W, H):
            sys.exit(f"{c['slug']}: saiu {tamanho_png(out)}, esperado {(W, H)}")
        destino.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(out, destino)


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("slugs", nargs="*")
    ap.add_argument("--lista", action="store_true", help="lista os slugs do capas.json")
    ap.add_argument("--faltando", action="store_true", help="gera todas as que ainda não têm PNG")
    ap.add_argument("--forcar", action="store_true", help="sobrescreve PNG existente")
    ap.add_argument("--html", action="store_true", help="grava só o HTML ao lado da saída")
    ap.add_argument("--saida", type=Path, default=SAIDA_PADRAO)
    ap.add_argument("--chrome", help="caminho do Chrome/Edge/Chromium")
    a = ap.parse_args()

    capas = {c["slug"]: c for c in json.loads(DADOS.read_text(encoding="utf-8"))}
    if a.lista:
        for s, c in capas.items():
            print(f"{'ok ' if (a.saida / f'{s}.png').exists() else '-- '} {s:45s} {c['title'].replace('<br>', ' ')}")
        return
    alvos = [s for s in capas if not s.startswith("_") and not (a.saida / f"{s}.png").exists()] if a.faltando else a.slugs
    if not alvos:
        ap.error("diga um ou mais slugs (ou --faltando / --lista)")
    faltam = [s for s in alvos if s not in capas]
    if faltam:
        sys.exit(f"slug fora do capas.json: {', '.join(faltam)}")
    nav = None if a.html else achar_navegador(a.chrome)
    for s in alvos:
        destino = a.saida / f"{s}.png"
        if a.html:
            h = a.saida / f"{s}.html"
            h.write_text(capa_html(capas[s]), encoding="utf-8")
            print("HTML", h)
            continue
        if destino.exists() and not a.forcar:
            print(f"pulei {s}: {destino.name} já existe (use --forcar pra refazer)")
            continue
        renderizar(capas[s], destino, nav)
        print(f"OK {W}x{H}  {destino}")


if __name__ == "__main__":
    main()
