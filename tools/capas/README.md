# Capas dos posts

Gera as capas 1200x630 de `assets/img/covers/` no padrão do blog. Funciona em qualquer PC que tenha
**Python 3.10+** e **Chrome, Edge ou Chromium**. Não instala nada, e as fontes já vêm em `fontes/`.

```bash
python tools/capas/capas.py --lista              # o que existe e o que falta
python tools/capas/capas.py nasa-open-redirect   # gera uma capa (pelo slug)
python tools/capas/capas.py --faltando           # gera todas as que ainda não têm PNG
python tools/capas/capas.py meu-post --html      # só o HTML, pra abrir no navegador e ajustar
```

## Capa nova

1. Acrescente uma entrada no `capas.json` (copie o `_template`):

   ```json
   {"slug": "meu-post", "title": "Título<br>com <b>destaque</b>", "hook": "Uma linha de gancho.",
    "icon": "bug", "badge": "WRITEUP · HC", "kicker": "ACERVO DE TI · CTF"}
   ```

2. Rode `python tools/capas/capas.py meu-post`.
3. No post: `image: /assets/img/covers/meu-post.png`.

### Campos

- **`slug`:** nome do PNG.
- **`title`:** o título.
  - `<br>` quebra a linha.
  - `<b>…</b>` deixa o trecho em ciano.
  - O tamanho sai sozinho pelo comprimento. Para fixar, use `size` em px.
- **`hook`:** o gancho, com até umas 2 linhas.
- **`icon`:** o ícone apagado do canto. Os disponíveis são:
  - shield, bug, code, db, server, terminal, key, radar, cloud, braces, phone, doc;
  - chain, clock, redirect, xml, flask, lock, flag, wifi, cube, globe, layers, foguete.

  Para criar um ícone novo, acrescente o desenho em `ICONES`, no `capas.py`, com viewBox 100x100 e traço.
- **`badge`:** a etiqueta do canto. Deixe vazio para não ter etiqueta.
- **`kicker`:** o sobretítulo. Os que já existem são:
  - `ACERVO DE TI · BUG BOUNTY`
  - `ACERVO DE TI · CTF`
  - `ACERVO DE TI · LINHA DE COMANDO`

## Regras

- **Capa que já existe não é refeita.** O script pula quem já tem PNG; só sobrescreve com `--forcar`. Capa publicada também está em cache de redes sociais, então para mudar uma, prefira um nome novo.
- **O visual imita as capas publicadas, não só o CSS.** O gerador antigo (WeasyPrint) não desenhava a grade e deixava o ícone escuro (preto a 12%). Este reproduz isso, para as capas novas combinarem com as antigas.
- **Fontes:** DejaVu Sans, com a licença em `fontes/LICENSE_DEJAVU.txt` (livre para redistribuir).
- **A pasta `tools/` fica fora do build do Jekyll** (`exclude` no `_config.yml`). Nada daqui vai para o site.
- **Capas de projeto (`proj-*.png`):** foram feitas por outro gerador e não estão no `capas.json`.
