#!/usr/bin/env python3
"""
Gera o app do DSV (Rodaliq em ambiente de desenvolvimento) a partir da cópia do app da PRODUÇÃO.

Uso:  python3 build_dsv.py --src /caminho/rodaliq --out /caminho/saida --config dsv.config.json

O que faz (e só isso):
  1. troca as 5 constantes que apontam para o banco/captcha da produção (SB_URL, SB_KEY, TS_KEY, TSF_KEY, TSF_URL);
  1b. troca o e-mail do Admin supremo escrito no código (ADMIN_MASTER, MAIL_RODALIQ) pelo "principal_email" do dsv.config.json;
  2. troca os 3 links do painel do Supabase da produção pelos do DSV (SUPA_USERS, SUPA_TAB, SUPA_SQL);
  3. põe a faixa "AMBIENTE DE DESENVOLVIMENTO" (texto, não só cor), título "Rodaliq DSV" e marcação noindex;
  4. troca o nome do cache do service worker e do app instalado (manifest) para não misturar com a produção;
  4b. põe uma faixa vermelha com o texto "DSV" nos ícones do app (instalado, iPhone e aba do navegador);
  5. NÃO copia o CNAME da produção; grava um CNAME próprio do DSV (dsv.rodaliq.com.br) e cria robots.txt bloqueando buscadores.

Travas: cada trecho trocado precisa aparecer EXATAMENTE o número esperado de vezes; se a produção mudar de
forma que isso deixe de valer, o script PARA e diz qual trecho, em vez de gerar um DSV pela metade.
Nenhum segredo entra aqui: SB_KEY é a chave pública (publishable) e TS_KEY é a chave pública do Turnstile.
"""
import argparse, json, os, re, shutil, sys

PROD_REF = "dazgckfmvopeqfxhemll"
PROD_TS = "0x4AAAAAAGJKrhLLBnIrG5RL"
DSV_DOMINIO = "dsv.rodaliq.com.br"

def falha(msg):
    print("ERRO: " + msg, file=sys.stderr)
    sys.exit(1)

def troca(texto, padrao, novo, esperado, rotulo, regex=False):
    achados = len(re.findall(padrao, texto)) if regex else texto.count(padrao)
    if achados != esperado:
        falha(f"'{rotulo}': esperava {esperado} ocorrência(s), achei {achados}. A produção mudou; revise o script antes de gerar o DSV.")
    return re.sub(padrao, lambda m: novo, texto) if regex else texto.replace(padrao, novo)


def faixa_icone(im, topo, texto_y, fator_fonte):
    """Desenha a faixa vermelha com o texto DSV no ícone (respeita cantos transparentes do ícone)."""
    from PIL import Image, ImageDraw, ImageFont
    im = im.convert("RGBA")
    w, h = im.size
    camada = Image.new("RGBA", im.size, (0, 0, 0, 0))
    d = ImageDraw.Draw(camada)
    y0 = int(h * topo)
    d.rectangle([0, y0, w, h], fill=(176, 0, 32, 255))      # mesma cor da faixa do topo do app (#B00020)
    fonte = None
    for caminho in ("/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf", "/usr/share/fonts/truetype/google-fonts/Poppins-Bold.ttf"):
        if os.path.exists(caminho):
            fonte = ImageFont.truetype(caminho, max(8, int(h * fator_fonte)))
            break
    if fonte is None:
        falha("fonte para o texto DSV do ícone não encontrada.")
    d.text((w / 2, int(h * texto_y)), "DSV", font=fonte, fill=(255, 255, 255, 255), anchor="mm")
    # só pinta onde o ícone original é opaco (cantos arredondados continuam transparentes)
    alfa = im.getchannel("A")
    camada.putalpha(Image.composite(camada.getchannel("A"), Image.new("L", im.size, 0), alfa))
    return Image.alpha_composite(im, camada)

def icones_dsv(pasta):
    """Ícones do DSV = ícones da produção + faixa vermelha com o texto DSV (texto, não só cor)."""
    from PIL import Image
    #            arquivo                        topo  texto_y fonte
    cfgs = {"icon-192.png": (0.74, 0.875, 0.17), "icon-512.png": (0.74, 0.875, 0.17),
            "apple-touch-icon-180.png": (0.74, 0.875, 0.17), "favicon-32.png": (0.64, 0.82, 0.30),
            "icon-maskable-512.png": (0.69, 0.775, 0.14)}
    for nome, (topo, ty, ff) in cfgs.items():
        f = os.path.join(pasta, nome)
        im = Image.open(f)
        novo = faixa_icone(im, topo, ty, ff)
        if im.mode == "RGB":
            novo = novo.convert("RGB")
        novo.save(f)
    # favicon.svg (ícone vetorial da aba)
    sv = os.path.join(pasta, "favicon.svg")
    t = open(sv, encoding="utf-8").read()
    if "</svg>" not in t:
        falha("favicon.svg inesperado.")
    extra = ('<clipPath id="dsvc"><rect width="100" height="100" rx="24"/></clipPath>'
             '<g clip-path="url(#dsvc)"><rect y="72" width="100" height="28" fill="#B00020"/>'
             '<text x="50" y="92" text-anchor="middle" font-family="Arial,Helvetica,sans-serif" font-weight="700" font-size="20" fill="#FFFFFF">DSV</text></g>')
    open(sv, "w", encoding="utf-8").write(t.replace("</svg>", extra + "</svg>"))

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--src", required=True, help="pasta do app da produção (clone do repositório rodaliq)")
    ap.add_argument("--out", required=True, help="pasta de saída (vira o repositório rodaliq-dsv)")
    ap.add_argument("--config", required=True, help="dsv.config.json")
    a = ap.parse_args()

    cfg = json.load(open(a.config, encoding="utf-8"))
    for k in ("sb_url", "sb_key", "project_ref", "principal_email"):
        if not cfg.get(k) or "PREENCHER" in str(cfg[k]):
            falha(f"dsv.config.json: falta '{k}'")
    sb_url = cfg["sb_url"].rstrip("/")
    ref = cfg["project_ref"]
    if ref == PROD_REF or PROD_REF in sb_url:
        falha("a configuração do DSV aponta para o projeto da PRODUÇÃO. Abortado.")
    if not sb_url.startswith("https://" + ref):
        falha("sb_url não combina com project_ref.")
    # chave de teste oficial da Cloudflare Turnstile (sempre aprova): https://developers.cloudflare.com/turnstile/troubleshooting/testing/
    ts_key = cfg.get("ts_key", "1x00000000000000000000AA")
    if ts_key == PROD_TS:
        falha("ts_key do DSV não pode ser a chave da produção.")

    src = os.path.abspath(a.src)
    out = os.path.abspath(a.out)
    if src == out:
        falha("--out não pode ser a mesma pasta de --src.")
    h = open(os.path.join(src, "index.html"), encoding="utf-8").read()

    # 1) constantes do banco e do captcha
    h = troca(h, f"SB_URL='https://{PROD_REF}.supabase.co'", f"SB_URL='{sb_url}'", 1, "SB_URL")
    h = troca(h, r"SB_KEY='sb_publishable_[A-Za-z0-9_\-]+'", f"SB_KEY='{cfg['sb_key']}'", 1, "SB_KEY", regex=True)
    h = troca(h, f"const TS_KEY='{PROD_TS}';", f"const TS_KEY='{ts_key}';", 1, "TS_KEY")
    h = troca(h, f"do Turnstile ({PROD_TS}) guardada", "do Turnstile (chave de teste do DSV) guardada", 1, "comentário do TS_KEY")
    h = troca(h, f"const TSF_KEY='{PROD_TS}',", f"const TSF_KEY='{ts_key}',", 1, "TSF_KEY")
    h = troca(h, f"TSF_URL='https://{PROD_REF}.supabase.co/functions/v1/rodaliq-pedido'",
              f"TSF_URL='{sb_url}/functions/v1/rodaliq-pedido'", 1, "TSF_URL")

    # 2) links do painel do Supabase (senão um clique no Admin abriria a PRODUÇÃO)
    h = troca(h, f"https://supabase.com/dashboard/project/{PROD_REF}/", f"https://supabase.com/dashboard/project/{ref}/", 3, "links do painel Supabase")

    # 2b) e-mail do Admin supremo escrito no código da produção -> Admin supremo do DSV (nunca o e-mail real da produção)
    pe = cfg["principal_email"].strip().lower()
    if not re.fullmatch(r"[^@\s']+@[^@\s']+\.[^@\s']+", pe):
        falha("principal_email inválido.")
    for nome in ("ADMIN_MASTER", "MAIL_RODALIQ"):
        m_ = re.findall(r"const " + nome + r"='([^']+)';", h)
        if len(m_) != 1:
            falha(f"'{nome}': esperava 1 ocorrência, achei {len(m_)}. A produção mudou; revise o script.")
        if m_[0].lower() == pe:
            falha("principal_email do DSV não pode ser o e-mail da produção.")
        h = h.replace(f"const {nome}='{m_[0]}';", f"const {nome}='{pe}';", 1)
        prod_email = m_[0]

    # 3) identificação visual e noindex
    h = troca(h, "<title>Rodaliq – Gestão para quem “roda”</title>", "<title>Rodaliq DSV – Gestão para quem “roda”</title>", 1, "título")
    h = troca(h, '<meta name="theme-color" content="#14213D">',
              '<meta name="theme-color" content="#14213D">\n<meta name="robots" content="noindex,nofollow">', 1, "noindex")
    h = troca(h, '<meta name="apple-mobile-web-app-title" content="Rodaliq">',
              '<meta name="apple-mobile-web-app-title" content="Rodaliq DSV">', 1, "título do app no iPhone")
    faixa = ('<div id="dsvFaixa" role="note" style="position:sticky;top:0;z-index:2147483000;height:16px;overflow:hidden;white-space:nowrap;'
             'background:#B00020;color:#fff;font:700 min(10px,2.6vw)/16px Arial,sans-serif;text-align:center;letter-spacing:.3px;'
             'pointer-events:none">AMBIENTE DE DESENVOLVIMENTO · NÃO É O RODALIQ REAL</div>'
             '<style>header,.admStick{top:16px!important}</style>')  # cabeçalhos fixos do app ficam logo abaixo da faixa
    h = troca(h, "<body>", "<body>\n" + faixa, 1, "faixa DSV")
    # 3b) imagem de prévia do link (og:image / twitter:image) aponta para o DSV, para dar para testar a prévia antes de ir à produção
    og = re.search(r"og-rodaliq-\d+\.jpg", h).group(0)  # o nome muda quando a imagem é refeita
    h = troca(h, f"https://rodaliq.com.br/icons/{og}", f"https://{DSV_DOMINIO}/icons/{og}", 2, "imagem de prévia do link")

    # saída
    if os.path.exists(out):
        for nome in os.listdir(out):
            if nome == ".git":
                continue
            p = os.path.join(out, nome)
            shutil.rmtree(p) if os.path.isdir(p) else os.remove(p)
    else:
        os.makedirs(out)
    open(os.path.join(out, "index.html"), "w", encoding="utf-8").write(h)

    # 4) service worker e manifesto
    sw = open(os.path.join(src, "sw.js"), encoding="utf-8").read()
    sw = troca(sw, "const CACHE='rodaliq-v1';", "const CACHE='rodaliq-dsv-v2';", 1, "cache do sw.js")
    open(os.path.join(out, "sw.js"), "w", encoding="utf-8").write(sw)
    m = open(os.path.join(src, "manifest.json"), encoding="utf-8").read()
    m = troca(m, '"name": "Rodaliq – Gestão para quem “roda”"', '"name": "Rodaliq DSV (desenvolvimento)"', 1, "manifest name")
    m = troca(m, '"short_name": "Rodaliq"', '"short_name": "Rodaliq DSV"', 1, "manifest short_name")
    open(os.path.join(out, "manifest.json"), "w", encoding="utf-8").write(m)

    # 5) cópias sem alteração (NUNCA o CNAME)
    for nome in ("version.json",):
        shutil.copy2(os.path.join(src, nome), os.path.join(out, nome))
    for pasta in ("icons", "vendor"):
        shutil.copytree(os.path.join(src, pasta), os.path.join(out, pasta))
    icones_dsv(os.path.join(out, "icons"))  # 6) ícones próprios do DSV (faixa vermelha "DSV")
    open(os.path.join(out, "CNAME"), "w").write(DSV_DOMINIO + "\n")  # domínio do DSV, nunca o da produção
    open(os.path.join(out, "robots.txt"), "w").write("User-agent: *\nDisallow: /\n")
    open(os.path.join(out, ".nojekyll"), "w").write("")
    open(os.path.join(out, "LEIA-ME.txt"), "w", encoding="utf-8").write(
        "Rodaliq DSV - ambiente de desenvolvimento. Gerado automaticamente a partir do app da producao.\n"
        "Nao edite estes arquivos a mao: rode build_dsv.py. Nao e o Rodaliq real; so dados de teste.\n")

    # conferência final: nada da produção pode sobrar no DSV
    final = open(os.path.join(out, "index.html"), encoding="utf-8").read()
    for ruim in (PROD_REF, PROD_TS):
        if ruim in final:
            falha(f"sobrou '{ruim}' no index.html do DSV. Abortado.")
    if re.search(r"const (ADMIN_MASTER|MAIL_RODALIQ)='" + re.escape(prod_email) + "'", final):
        falha("sobrou o e-mail do admin da produção no código do DSV. Abortado.")
    cn = open(os.path.join(out, "CNAME")).read().strip()
    if cn != DSV_DOMINIO:
        falha(f"CNAME do DSV deveria ser {DSV_DOMINIO}, achei '{cn}'. Abortado.")
    print(f"OK: DSV gerado em {out} (a partir de {src})")

if __name__ == "__main__":
    main()
