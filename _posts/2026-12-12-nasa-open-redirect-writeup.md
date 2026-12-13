---
title: "Como achei uma falha no login da NASA (e tudo que tentei no caminho)"
description: 'A história real de uma caçada de bug bounty na NASA: recon em 81 mil subdomínios, garimpo de CGI legado, a página de login (SSO) da JPL, um XSS que não colou e me mostrou a falha de verdade, uma tentativa de CRLF e um Open Redirect que a NASA corrigiu, com Hall of Fame e carta de reconhecimento no fim. Do zero, explicando tudo.'
author: matheus
date: 2026-12-12 12:00:00 -0300
last_modified_at: 2026-12-12 12:00:00 -0300
categories: [Bug Bounty, Casos Reais]
tags: ["Bug Bounty", "NASA", "JPL", "Bugcrowd", "VDP", "Open Redirect", "CWE-601", "SSO", "CGI", "Recon", "XSS", "CRLF", "Phishing", "Hall of Fame"]
pin: false
comments: true
image: /assets/img/covers/nasa-open-redirect.png
math: false
mermaid: true
---

## Como eu achei uma falha no login da NASA

Esse texto é sobre a jornada, com meus passos e erros, de como eu saí de um "dar uma olhadinha na NASA" e cheguei numa falha no sistema de login da **JPL** (Jet Propulsion Laboratory), o laboratório da NASA que constrói e opera as sondas e os rovers que andam por Marte. A falha era um **Open Redirect**: qualquer pessoa sem autenticação nenhuma conseguia montar um link 100% NASA, que jogava quem clicasse pra qualquer site da internet. A NASA aceitou o report, meu usuário entrou pro **Hall of Fame** do programa, a falha foi corrigida em mais de 90 dias e, no fim, chegou a **carta de reconhecimento** e, com isso, a permissão para soltar essa publicação.

Open redirect é bug **modesto**, eu sei, não é o RCE dos sonhos (aquela falha que te dá controle do servidor), mas te resulta na mesma 'recompensa'. A **caçada** (o raciocínio, as ferramentas e, principalmente, os testes que **deram errado** e que por isso mesmo me mostraram onde a falha estava) é o músculo que você treina pra, um dia, achar o bug grande. Escrevi pensando em quem tá começando: cada termo técnico (CGI, SSO, reflexão, XSS, CRLF…) é explicado numa caixinha de conceito na hora em que entra na história. Se você já é casca-grossa, pula as caixinhas.

> Programa: **NASA Vulnerability Disclosure Program** no Bugcrowd, a plataforma que faz a ponte entre pesquisadores e empresas. É um VDP, um programa de **reconhecimento**: não paga dinheiro, rende Hall of Fame (a lista pública de quem reportou falha válida) + carta padrao de reconhecimento oficial e assinada.
>
> Escopo, ou seja, o que eu tenho autorização pra testar: a política vale pros sistemas da NASA acessíveis pela internet, a partir dos domínios listados no programa, e `nasa.gov` é um deles. O `sso1.jpl.nasa.gov` mora debaixo dele, e o report foi aceito pela própria NASA. Tudo aqui foi com prova mínima, sem tocar em dado de ninguém, e só tá sendo publicado depois da correção (e do prazo que a NASA pede antes de qualquer divulgação). A nota de ética tá no fim e não é enfeite.
{: .prompt-tip }

{% comment %} VÍDEO: escondido até sair no YouTube (terça). Pra mostrar, apague esta linha e a do endcomment lá embaixo.

### Prefere ver em vídeo?

Essa história também virou vídeo no canal (foco em gente de fora da bolha), com as animações de cada etapa e um desafio no começo (que aqui já teve spoiler da resposta, haha).

{% include embed/youtube.html id='3eN_ZZgrasQ' %}

 - Problema com o vídeo? então clique [aqui](https://youtu.be/3eN_ZZgrasQ) para ver diretamente do youtube.

O vídeo conta a história; aqui eu entro nos detalhes técnicos que não cabem nele: os comandos, a bateria de evasão do XSS e o report inteiro, palavra por palavra.
{% endcomment %}

---

## 1. A regra é entender o fluxo

Tem uma armadilha que quase todo iniciante cai: abrir o Burp (a ferramenta que intercepta o tráfego do navegador) e sair jogando payload (texto de ataque) em tudo, enquanto fica abusando dos templates de Nuclei adoidado. Não funciona. Antes de atacar qualquer coisa, eu preciso **entender o fluxo**.

**Fluxo** é o caminho que as coisas fazem dentro de uma aplicação: o que o seu navegador manda, o que o servidor responde e quem decide o quê em cada etapa. E tem um detalhe que muda tudo: o seu navegador é o **cliente**, e tudo que ele manda (a URL, os campos de um formulário, os cabeçalhos) passa pela sua mão. Dá pra ver e dá pra editar. Por isso a pergunta que move tudo em segurança web é esta:

> **"O servidor tá confiando em alguma coisa que veio do cliente?"** Pode ser um `id` na URL, o preço no carrinho, um cabeçalho ou (spoiler) uma URL de destino. Quase todo bug nasce de uma resposta "sim" mal-resolvida pra essa pergunta.
{: .prompt-tip }

Um detalhe importante pra todo o resto do texto: eu não tinha conta nem senha de nada da NASA. Em nenhum momento eu tive login, sessão ou acesso a sistema interno. Tudo que aparece aqui foi feito com o mesmo acesso que qualquer pessoa na internet tem: mandar uma requisição e ler a resposta. E é justamente lendo essas respostas, uma por uma, que você descobre **em que o servidor confia**, porque o bug mora onde alguém confia sem conferir.

E quando um teste "dá errado", isso não é fracasso, é informação: você acabou de descobrir que ali o servidor confere alguma coisa (ou seja, já está começando a entender a lógica comportamental dele). Cada teste que falha desenha mais um pedaço do mapa, mostrando o que o servidor valida, onde confia e onde desconfia. Foi *exatamente* assim que eu achei essa falha: com um teste que não funcionou.

Um "atalho" geralmente envolve ter experiências com sistemas parecidos. Cada tipo de sistema tem seus pontos fracos de costume, e conhecer esses padrões te diz onde olhar primeiro. Não é o mapa *deste* alvo, é o jeito que *esse tipo* de sistema costuma ser feito. Nessa história eu tive ideia de dois desses padrões, e mostro cada um quando ele entrar em cena.

Foi com essa cabeça que cheguei na NASA. A pergunta era pragmática: onde ainda sobrevive bug num alvo gigante, revirado por milhares de pessoas? Se eu tô buscando falha num sistema grande, não dá pra ficar revirando onde todo mundo tá olhando. A aposta era **sistema legado**: código antigo, escrito antes das proteções que os frameworks de hoje (as bases prontas em que os sites modernos são construídos) já trazem de fábrica. Mirei aí.

---

## 2. Recon: mapeando a superfície

### O que é Recon?

**Recon** (reconhecimento) é o trabalho de mapear **tudo** que o alvo expõe. Pra mim é onde sai quase todo resultado em bug bounty: o bug raramente tá na página principal, que mil pessoas já chutaram. Tá no sistema esquecido que ninguém anotou. (Tem um post inteiro da série só sobre isso: [Recon & Discovery](/posts/recon-discovery/).)

O primeiro passo é levantar os **subdomínios**: os endereços "filhos" do domínio principal, os nomes que vêm antes do `nasa.gov`, tipo `science.nasa.gov`, `images.nasa.gov`, `api.nasa.gov`. Cada um costuma ser um sistema diferente, com as suas próprias regras. E `nasa.gov` tem dezenas de milhares deles. Pra mapear isso usei o arsenal do **ProjectDiscovery**.

#### `subfinder` — juntando os subdomínios

```bash
subfinder -d nasa.gov -all -silent -o subs.txt
```

**O que é?** Um enumerador **passivo** de subdomínios. "Passivo" = ele não encosta na NASA; ele pergunta pra fontes públicas (logs de certificados TLS, bases de DNS passivo, motores de busca) quais `*.nasa.gov` já foram vistos por aí. Sem tocar no alvo, sem fazer barulho à toa.

**Explico cada parâmetro:**
- `-d nasa.gov` → o **d**omínio raiz.
- `-all` → usa **todas** as fontes (mais lento, lista mais completa).
- `-silent` → cospe só os domínios, sem banner.
- `-o subs.txt` → arquivo de saída (**o**utput).

Resultado: **~81 mil subdomínios**. Olhei a contagem e já sabia: a maioria é fantasma, nome antigo que ficou registrado em algum lugar e não responde mais, sistema desativado, abandonado. Mas 81 mil. Agora eu precisava saber quais desses ainda **respondem de verdade**.

#### `httpx` — vendo quem responde e o que roda ali

```bash
httpx -l subs.txt -sc -title -tech-detect -server -cname -o vivos.txt
```

**O que é?** Pega a lista gigante e faz uma requisição HTTP em cada host (cada endereço da lista), dizendo quais respondem e **o que** são.

**Explico cada parâmetro:**
- `-l subs.txt` → **l**ista de entrada.
- `-sc` → mostra o **s**tatus **c**ode (200 ok, 301 redireciona, 403 proibido…).
- `-title` → o `<title>` da página (dá pra sacar o que é).
- `-tech-detect` → fingerprint da stack (Apache, WordPress, etc.).
- `-server` / `-cname` → o header `Server` e pra quem o DNS aponta.

Dá pra fazer os dois numa linha só, passando a saída de um direto pro outro: `subfinder -d nasa.gov -all -silent | httpx -sc -title -td`.

> **Fica de olho nos recursos:** rodar `httpx` em dezenas de milhares de hosts é trabalho pesado, consome memória e banda. Roda um job grande por vez, em background, e evita deixar várias ferramentas brigando pela máquina ao mesmo tempo. Recon em escala pede um pouco de disciplina de recurso.
{: .prompt-tip }

**O que o recon me contou:** esse filtrinho derrubou os 81 mil pra **~1.400 hosts vivos** (os que responderam), e a esmagadora maioria estava atrás de CDN (uma camada de proteção e cache na frente do site, tipo Cloudflare/CloudFront) ou pedindo login. Os sites "bonitos" e institucionais (tipo `science.nasa.gov`) são **bem protegidos**. Bug fácil não tava ali. Eu precisava do que costuma ficar esquecido: o **legado**.

---

## 3. Garimpando CGI legado (e as ferramentas que eu tentei)

### O que é CGI?

**CGI** (Common Gateway Interface) é o jeito **antigo** (anos 90 e 2000) de um servidor web rodar um programa pra gerar página dinâmica. Cada endereço terminando em `.cgi` é como se fosse um programinha rodando no servidor: você acessa `algo.cgi?parametro=valor`, o servidor roda um script (quase sempre em **Perl** `.pl`, C, ou shell `.csh`) passando aquele `parametro`, e o script lê o que veio na URL e monta a página na hora.

Por que eu fui atrás disso? Porque CGI é **velho**. Código de 2003 não nasceu com as proteções que os frameworks modernos dão de graça (escapar saída, validar entrada). É em código assim que ainda se acha XSS refletido e injeção de comando (calma, o XSS ganha caixinha própria quando entrar na história). E na NASA, que tem montanhas de sistema científico legado, isso historicamente rendeu Hall of Fame. Esse foi o primeiro padrão que eu levei de outros alvos: eu já sabia mais ou menos onde esses CGIs costumam vacilar.

> **O que é um parâmetro de URL?** Naquele `algo.cgi?busca=marte&pagina=2`, tudo depois do `?` é a **query string**. Cada `nome=valor` separado por `&` é um **parâmetro**. O servidor lê esses valores pra decidir o que fazer. Se ele age sem conferir (lembra a pergunta-guia?), nasce o bug. O vilão dessa história vai se chamar `requested_uri`.
{: .prompt-info }

### Como achar URLs com parâmetro sem clicar em 1.400 sites?

Eu não vou abrir host por host na mão. Preciso de fontes que **já saibam** quais URLs (com parâmetro) existem nesses domínios. Aqui usei e tentei algumas ferramentas, e vale explicar cada uma, porque nem toda serve pra tudo (Gau, Wayback Machine, Common Crawl, AlienVault OTX, urlscan):

O **`gau` (Get All URLs)** junta URLs conhecidas de várias fontes de uma vez. Eu rodei nos hosts vivos da NASA esperando uma enxurrada de endpoints `.cgi`/`.pl` com parâmetro.

```bash
cat vivos.txt | gau --threads 5
```

**Deu fraco.** Pra esses hosts, o `gau` voltou quase vazio e ainda travava nas fontes lentas. A ferramenta não é ruim, longe disso. É que a NASA já foi tão revirada que essas fontes "tudo de uma vez" engasgam. Esperei uns minutos, vi que não ia render e parti pra outra.

A **Wayback Machine (CDX API) direto.** O Internet Archive arquiva URLs há décadas; a CDX API deixa consultar tudo de um domínio.

```bash
curl 'https://web.archive.org/cdx/search/cdx?url=nasa.gov&matchType=domain&filter=original:.*cgi-bin.*'
```

**Timeout.** `nasa.gov` é grande demais, e varrer o índice inteiro estoura o tempo mesmo com filtro. Beco sem saída número dois.

O **`nuclei`, e o por que NÃO foi a ferramenta aqui:** Aproveito pra explicar, porque muita gente acha que é só apontar o `nuclei` e ele acha tudo. O **`nuclei`** é um scanner baseado em *templates*, ele tem milhares de assinaturas de falhas **conhecidas**, como CVEs (as falhas já catalogadas publicamente, cada uma com um código), configs erradas e painéis expostos, e testa o alvo contra elas. Ele é ótimo pra "será que esse host tem aquela CVE famosa?". Ele acha assinatura conhecida, mas **não** um problema de **lógica da aplicação**, como um open redirect escondido num encaminhador, por exemplo. Scanner automático acha o que já é conhecido; bug de lógica como esse só cai se tiver gente lendo, entendendo e testando o fluxo da aplicação. Não tem template pra isso. (Usei `nuclei` em outras partes da caçada mais ampla; pra ESSA falha ele não tinha o que fazer.)

Agora, o **urlscan foi a fonte que destravou.** O **urlscan.io** é um serviço que escaneia e arquiva páginas (quem submeteu, prints, todas as requisições) e tem uma **API de busca gratuita** que indexa URL por domínio e responde **rápido**.

```bash
curl -s 'https://urlscan.io/api/v1/search/?q=task.domain:nasa.gov%20AND%20page.url:"cgi-bin"&size=200'
```

`task.domain:nasa.gov` filtra o domínio; `page.url:"cgi-bin"` pega só URLs que contêm `cgi-bin`; `size=200` traz até 200 por página. Variei o padrão (`cgi-bin`, `.pl`, `.cgi`, `.csh`, `.php` - incluí `.php`, que não é CGI, mas é outro stack que pode vacilar também dependendo do caso) e juntei tudo, deduplicando por host. Saíram poucos candidatos com parâmetro, e um me fez parar.

> **Cuidado com dado velho:** muita coisa do urlscan é de 2021–2023. Vários hosts "suculentos" da NASA hoje são NXDOMAIN (sumiram) ou internos. Eu me animei com um servidor **IBM Cognos** e dois logins **ASP.NET** com parâmetro de redirect, e os três não respondiam de fora (hosts internos do JSC, o Johnson Space Center, mortos pra mim). Sempre confirme se o endereço **ainda existe** antes de empolgar.
{: .prompt-warning }

No fim, ferramenta é meio, não muleta. O `gau` e o Wayback não couberam aqui, o `nuclei` não tinha o que fazer, e tudo bem. O que importa é entender o que cada uma faz pra trocar na hora certa, em vez de insistir na que não serve. Desta vez quem coube foi o `urlscan`; no próximo alvo vai ser outra.

---

## 4. O SSO da JPL entra na história

Entre os candidatos, um estava **vivo** e cheirava bem:

```
https://sso1.jpl.nasa.gov/cgi-bin/session/login.cgi?resource_url=...&challenge_url=...&request_id=...&locale=...
```

<!-- imagem: raw/prints/login-sso.png (a tela "JPL Login" com sso1.jpl.nasa.gov na barra) -->

Repara que o endereço já entrega duas pistas de uma vez: `sso1` no começo e `cgi-bin` no caminho. O `cgi-bin` era exatamente o legado que eu tava procurando. E o `sso1` é o que eu explico agora.

### O que é SSO? E OAM?

**SSO** (Single Sign-On, "login único") é o sistema central que te deixa logar **uma vez** e acessar vários sistemas internos sem precisar ficar logando toda hora. `sso1.jpl.nasa.gov` é o login único da JPL. E esse é o segundo padrão que eu já trazia na cabeça: eu sabia como um SSO costuma funcionar por dentro.

O header `Server: Oracle-HTTP-Server`, somado a ser um portal de login com caminhos `/cgi-bin/session/`, é a assinatura típica do **Oracle Access Manager (OAM)** — o software de SSO da Oracle. (Cuidado: o header sozinho não prova nada, é só um servidor web genérico, tipo Apache. Quem entrega é o conjunto: servidor Oracle + fluxo de login + esses caminhos. E saber o produto ajuda a prever como ele trata parâmetro de redirect.)

E aqui entra a parte de **entender o fluxo**, o coração dessa caçada. Na prática, um SSO funciona assim: você tenta abrir um sistema interno, ele te manda pro login único e, quando você é autorizado, precisa ser mandado **de volta** pro sistema que você tentou abrir antes. Ou seja, ele não precisa apenas te autenticar: ele precisa saber te mandar pro lugar certo.

```mermaid
flowchart LR
    A[Você tenta abrir<br/>um sistema da JPL] --> B[Sistema te manda<br/>pro SSO: login.cgi]
    B --> C{Você loga}
    C --> D[SSO te devolve<br/>pro sistema original]
    D -.como ele sabe pra onde voltar?.-> E[pela URL no<br/>parametro resource_url]
```

Sacou o problema? Pro SSO te devolver depois do login, ele precisa saber qual sistema você tentou abrir, porque é pra lá que ele vai te mandar de volta. E ele guarda esse endereço de volta num **parâmetro de URL**, o `resource_url`. Só que esse destino viaja **na URL**, e quem manda a URL é o seu navegador, ou seja, você. Dá pra reescrever o que tá escrito ali. Se o servidor não conferir esse endereço, ele vai decidir pra onde te jogar confiando numa coisa que veio do cliente. A pergunta-guia acendeu uma luz vermelha bem aqui. Guarda essa informação.

### Lendo onde os parâmetros caem

Mandei um marcador benigno em cada parâmetro só pra ver **onde** ele reaparecia no HTML (é só leitura — `GET` — não muda nada):

```bash
curl -s 'https://sso1.jpl.nasa.gov/cgi-bin/session/login.cgi?resource_url=zPACO&request_id=zREQ'
```

E caramba, o `zPACO` (testado no `resource_url`) voltou em **4 lugares**:

```html
<input type="hidden" name="resource_url" value="zPACO">
<a href="/cgi-bin/session-heimdal/forward.cgi?requested_uri=zPACO">Kerberos ticket</a>
<a href="/cgi-bin/session-rsa/forward.cgi?requested_uri=zPACO">RSA token</a>
<a href="login.cgi?requested_uri=zPACO&is_smartcard=1">Smartcard</a>
```

> **O que é "reflexão"?** É quando o valor que você manda na URL **reaparece** ("reflete") na página. Reflexão é o primeiro ingrediente de um XSS refletido (a falha da próxima seção): se o que você manda volta no HTML **sem tratamento**, talvez você consiga mandar **código** no lugar de texto.
{: .prompt-info }

Repara onde ele caiu. Uma vez num `value="..."`, um campo escondido do formulário, com o atributo entre aspas duplas. E três vezes dentro de links (`href="..."`), só que com **outro nome**, `requested_uri`. Não é outro dado, é o mesmo endereço de volta. A página de login recebe o destino como `resource_url` e repassa pros links como `requested_uri`. E dois desses links apontam pra um tal de `forward.cgi` ("encaminhador"). Guarda ele num canto da cabeça, a ficha só vai cair quando o XSS falhar.

---

## 5. Tentei XSS primeiro (e não colou)

### O que é XSS?

**XSS** (Cross-Site Scripting) é quando você injeta **JavaScript** numa página que **outra pessoa** vai abrir, e o navegador dela executa o seu código (roubar sessão, redirecionar, etc). A raiz é sempre a mesma, o servidor tratou o **seu texto como código**. (Tem post da série sobre isso também: [XSS e HTML Injection](/posts/xss-html-injection/).)

Se você também é hunter, deve ter pensado a mesma coisa que eu quando viu texto refletido no HTML: provavelmente é um XSS. Como o `resource_url` caía dentro de `value="..."`, a ideia clássica é **quebrar a aspa dupla** pra escapar do atributo e injetar uma tag, tipo `"><svg ...>`. Mas, em vez de já jogar um `alert`, eu faço o teste **diagnóstico**: mando só os caracteres "perigosos" e vejo **quais sobrevivem crus**. Sentir o terreno antes de mandar o payload.

E não passou. Mapeei o filtro:

| Caractere | O que o servidor fez |
|---|---|
| `<` (menor que) | **bloqueou** — respondeu `302` e me chutou pra outra página |
| `>` (maior que) | **bloqueou** — `302` |
| `"` (aspa dupla) | **escapou** — virou `&quot;`, inofensiva |
| `'` (aspa simples) | passou cru, mas o atributo é `value="..."` (aspas **duplas**), então a aspa simples não fecha nada — fica só texto |

Sem `<` e `>`, não injeto tag. Com a `"` escapada, não quebro o atributo. **Fechado.**

### Mas e o XSS de gente grande? (testei uma bateria de evasão)

E aqui muita gente para. Vê o primeiro `<` virar `&lt;` e fecha o Burp. Eu não parei porque filtro de caractere quase sempre tem **brecha de ordem**. Entenda: se o servidor primeiro filtra e *depois* decodifica, dá pra esconder o `<` como `%253C`, que ele lê como texto inofensivo, deixa passar, e só decodifica pra `<` *depois* que o filtro já foi embora. Entende? Então, rodei a bateria de evasão (tudo `GET`, marcador benigno `<b>`, sem JavaScript só pra ver se o `<` passa):

| Técnica de evasão | Por que poderia funcionar | Resultado |
|---|---|---|
| **Double/triple URL-encode** (`%253C`, `%25253C`) | se o servidor decodifica 2× | passou, mas voltou **literal** (`%3C`) — não decoda duas vezes |
| **Fullwidth Unicode** `＜` (`%EF%BC%9C`) | se ele normaliza Unicode→ASCII | passou, mas **não normaliza** (fica `＜`, não vira tag) |
| **Overlong UTF-8** (`%C0%BC`) | parsers frouxos aceitam | byte descartado/mangled |
| **Null / tab / CR antes do `<`** (`%00<`, `%09<`, `%0d<`) | confundir o validador | `302` — o `<` ainda é pego |
| **HTTP Parameter Pollution** (`resource_url` duplicado) | servidor pega o "outro" valor | `302` |
| **Nome de parâmetro poluído / dotted** (`resource_url.x=<b>`) | truque clássico de CGI legado da NASA | `302` |
| **Injeção no NOME do parâmetro** (`<b>=1`) | às vezes o nome reflete cru | passou, mas o nome **não reflete** |
| **Outros params** (`request_id`, `locale`) | filtro só num campo | mesmo `302` em todos |

**Veredito: o XSS está morto.** Aqui o servidor filtra o byte cru, **antes** de qualquer decode. Por isso o double-encode e o Unicode não furaram: não existe a tal brecha de ordem. E ele bloqueia `<`/`>` em **qualquer** parâmetro, antes de refletir. Pra um CGI legado, é um filtro surpreendentemente bem-feito. Infelizmente, nesse caso aqui, o XSS tava descartado (infelizmente pra mim, que tava caçando a falha; pra NASA e pra quem usa esse login, ainda bem). **Anota a bateria acima**: ela vale pra qualquer filtro de XSS que você cruzar.

> **A lição que vale o post inteiro:** o teste que falhou **me deu o mapa**. Pra testar o XSS, eu tive que mapear *onde* o `resource_url` refletia, e foi aí que eu **enxerguei** que ele também ia parar dentro de `href="...forward.cgi?requested_uri=..."`. Um encaminhador que recebe uma URL de destino… isso é a cara de um **Open Redirect**. Parecia um beco sem saída, mas o esforço de tentar o XSS me mostrou o que tava na linha de baixo. Meu olho tava grudado no XSS, e o que importava era aquele `forward.cgi` recebendo uma URL inteira. Quase passei batido.
{: .prompt-tip }

---

## 6. O `forward.cgi` e o Open Redirect que apareceu

### O que é Open Redirect?

**Open Redirect** (CWE-601) é quando uma página te **redireciona pra qualquer URL** que um parâmetro mandar, **sem validar** se aquele destino é confiável. Por que importa? **Phishing.** O atacante manda um link que **começa em `sso1.jpl.nasa.gov`**. A vítima olha, vê que é a NASA, confia e clica. Só que o servidor a joga numa página do atacante. E o melhor pro atacante é que só precisa de uma URL, credibilidade para facilitar a engenharia social ele ganha de graça. Os caracteres que o filtro bloqueava **não fazem falta** aqui. (A classe inteira, com bypasses e chaining, tá no post [Open Redirect: o trampolim subestimado](/posts/open-redirect/).)

> **O que são o `302` e o `Location`?** Quando um site te redireciona pra outro endereço, a resposta vem com um status `3xx` (aqui, `302 Found`), que diz ao navegador "vai pra outro lugar", e um cabeçalho chamado **`Location`**, que diz **qual**. O navegador recebe isso e obedece na hora, sem questionar. Se o servidor enfia a **minha** URL no `Location` sem checar, ele virou meu trampolim.
{: .prompt-info }

O `forward.cgi` ("forward" = encaminhar) recebe o `requested_uri`, aquele mesmo endereço de volta que a página de login repassou, e, pela cara, **redireciona** pra lá. Então o `resource_url` é como a página de login fica sabendo pra onde você queria ir, e o `requested_uri` é de onde o encaminhador lê pra onde vai te mandar. E se eu trocasse o destino por um site de fora? Será que eles validam?

E não era um encaminhador só. Os dois que apareceram na reflexão moram nas pastas `session-heimdal` e `session-rsa`. Pelos nomes, a ideia era segurança: o **RSA** é famoso pelo token de senha temporária (o RSA SecurID, aquele chaveirinho com um número que muda a cada minuto) e o **Heimdal** é uma implementação do Kerberos, um sistema de autenticação. E os dois têm cara de variações de uma pasta `session`… que existe: é a do próprio endereço que eu estava testando (`/cgi-bin/session/login.cgi`). No mesmo servidor, então, eram **três**: `session`, `session-rsa` e `session-heimdal`.

Abri o Burp e testei cada um (de novo: só `GET`, eu só leio pra onde o servidor me manda, nada de dano). Pra facilitar, no destino eu coloquei só duas barras: `requested_uri=//`. Duas barras é o começo de um endereço "relativo ao protocolo" (`//site.com` = "mesmo protocolo, outro site"); se o servidor devolve isso cru no `Location`, ele não tá olhando o domínio de jeito nenhum.

Comecei pelos que estavam na página. Primeiro, o `session-rsa` e… falhou. Putz, ele tá validando: ignorou o meu destino e me devolveu pra página do próprio laboratório (`https://jpl.nasa.gov`). Então o servidor verifica de verdade quando eu tento mudar. Aqui eu confesso que já me deu uma desanimada. Mas bora testar os três. Quando chegou a vez do `session/forward.cgi` "puro", o caminho que eu montei na mão:

```
GET /cgi-bin/session/forward.cgi?requested_uri=// HTTP/1.1
Host: sso1.jpl.nasa.gov

HTTP/1.1 302 Found
Server: Oracle-HTTP-Server
Location: //      <-- devolveu cru, sem conferir nada
```

Caraca, ele foi! Rapaz, eu nem acreditei. Sentei reto na cadeira. Repara também que, na requisição, os únicos cookies eram os de analytics do próprio site: nada de sessão, nada de login.

<!-- imagem: raw/prints/print-Burp-1.png (Burp: GET /cgi-bin/session/forward.cgi?requested_uri=// → 302, Location: //) -->

> Esse print do Burp é de uma rodada que eu refiz uns dias depois do report, só pra ter material pro post e pro vídeo. O teste foi o mesmo.
{: .prompt-info }

Aí confirmei com um destino completo, no `curl`:

```bash
curl -is 'https://sso1.jpl.nasa.gov/cgi-bin/session/forward.cgi?requested_uri=https://example.com/'
```

Resposta:

```
HTTP/1.1 302 Found
Server: Oracle-HTTP-Server
Location: https://example.com/      <-- ele me joga pra fora, pro destino que EU escolhi
```

`302`, com o `Location` apontando pro **meu** destino. Sem login, sem cookie, sem nada, e o servidor da NASA me jogando pra qualquer URL que eu quisesse. Confirmei com `http://`, com outros domínios, repeti pra ter certeza que não era sorte. Testando no navegador com o meu blog no destino, ele realmente entrou no meu blog. Tudo obedeceu.

<!-- imagem: raw/prints/print3-network.png (DevTools: 302 Found, Location: https://matheuslaidler.github.io/, Server: Oracle-HTTP-Server) -->

### O que essa falha é (e o que ela NÃO é)

Repara no que essa falha **não** é: Ninguém ganha acesso a conta, ninguém entra em sistema nenhum, nada lá de dentro da NASA fica exposto. E ela nem depende da página de login. A falha está no encaminhador, que mora no mesmo servidor do SSO e responde sozinho, direto pela URL, pra qualquer pessoa, sem login nenhum. Por isso deu pra testar abrindo o `forward.cgi` direto, sem passar pela tela de login.

O que ela entrega é a **credibilidade do endereço**, um link oficial da NASA, com o cadeado do HTTPS e tudo, que leva pra onde o atacante quiser. No vídeo eu mostro isso com um cenário fictício de phishing: alguém da JPL recebe um link "urgente" que começa em `sso1.jpl.nasa.gov`, cai numa cópia da tela de login hospedada num domínio parecido e digita a senha ali, no site do atacante. A senha nem passa pela NASA, o open redirect só empresta a credibilidade do endereço verdadeiro.

E como o link funcionava sem login nenhum, qualquer um podia usar o nome da NASA pra mandar gente pra onde quisesse (fiz o teste com um amigo no Discord, ele escolheu o destino e caiu lá). Quem fica com a reputação manchada é a NASA.

Percebe? Uma falha de criticidade baixa pro bug bounty pode ter um impacto enorme na vida de milhares de pessoas e na reputação de uma organização.

### A prova de que é bug, não "é assim mesmo"

O bom triador vai perguntar: *"e se esse encaminhador foi feito pra redirecionar, é o trabalho dele?"*. Aqui veio o achado que **blindou** o report. Lembra dos três encaminhadores? No **mesmo host**, os dois **irmãos**, que recebem o mesmíssimo parâmetro (são aqueles que apareceram na página de login como "Kerberos ticket" e "RSA token"), **recusam** o destino externo:

```bash
curl -is '.../cgi-bin/session-rsa/forward.cgi?requested_uri=https://example.com/'
# Location: https://jpl.nasa.gov      <-- ignorou o externo, mandou pra casa (CORRETO)

curl -is '.../cgi-bin/session-heimdal/forward.cgi?requested_uri=https://example.com/'
# Location: https://jpl.nasa.gov      <-- idem, validado
```

| Endpoint | mandei `requested_uri=https://example.com/` | resultado |
|---|---|---|
| `/session/forward.cgi` | externo | **302 → https://example.com/** ❌ vulnerável |
| `/session-rsa/forward.cgi` | externo | 302 → https://jpl.nasa.gov ✅ valida |
| `/session-heimdal/forward.cgi` | externo | 302 → https://jpl.nasa.gov ✅ valida |

Ou seja, **a conferência JÁ existe no próprio servidor**: dois encaminhadores leem o destino, veem que é de fora e te mandam pra página principal (`https://jpl.nasa.gov`). Só esqueceram de fazer isso no terceiro. Foi aqui que eu sorri: o "talvez seja de propósito" morreu na hora e virou "é um controle faltando, e dá pra provar". Esse virou o argumento mais forte do report.

---

## 7. Tentando escalar com CRLF (e por que parou no P4)

Caçador bom não para no primeiro bug, tenta **escalar** pra algo maior. Como o `requested_uri` ia parar **dentro de um cabeçalho HTTP** (o `Location`), a primeira coisa que vem na cabeça é quebrar uma linha e injetar um cabeçalho novo: **CRLF Injection**.

### O que é CRLF Injection / Response Splitting?

`CRLF` são dois caracteres invisíveis: **Carriage Return** (`\r`, `%0d`) + **Line Feed** (`\n`, `%0a`) — o "Enter" que separa uma linha de cabeçalho HTTP da próxima. Se eu conseguir injetar um `\r\n` no `Location`, eu posso **forjar cabeçalhos novos** (ou o corpo) da resposta. Isso é **HTTP Response Splitting** (CWE-113), bem mais grave: dá pra envenenar cache, forjar cookie, até XSS. Saltaria de P4 pra P2/P3 (P de prioridade; explico essa escala na próxima seção). Mais no post [CRLF e Request Smuggling](/posts/crlf-request-smuggling/).

Testei (marcador benigno, sem exploit real):

```bash
curl -is '.../forward.cgi?requested_uri=https://example.com/%0d%0aX-Crlf-Test:%20zzz'
```

Resposta: **`500 Internal Server Error`**, com o corpo entregando:

```
<h1>Software error:</h1>
Invalid header value contains a newline not followed by whitespace: location="https://example.com/
X-Crlf-Test: zzz" at /usr/share/perl5/vendor_perl/CGI.pm line 1561.
```

<!-- imagem: raw/prints/print-Burp-2.png (Burp: o 500 com o erro do CGI.pm) -->

Lendo com calma: a biblioteca Perl **CGI.pm**, que monta a resposta, **detectou** a quebra de linha e **abortou** (erro 500) em vez de aceitar. Foi o próprio script em Perl barrando. A proteção contra CRLF existe, não dá response splitting. O `X-Crlf-Test` que aparece é só a mensagem de erro **ecoando** o que mandei (está no *corpo* da página de erro, não é um header injetado de verdade).

> **Sem enfeitar:** esse 500 vaza um caminho interno do servidor (`/usr/share/perl5/vendor_perl/CGI.pm`), um info-disclosure fraquinho. É baixo demais pra report sozinho, e empilhar finding fraco num report bom só **dilui**. Deixei de fora. Teto da escalada: **P4 (open redirect)**. Não inflei.
{: .prompt-warning }

E tem um detalhe de timing que pesa: eu resolvi parar por aqui pra não perder o open redirect. Em bug bounty, se alguém reporta a mesma falha antes de você, o seu vira **duplicado** e não conta. Já tinha o achado e o argumento dos irmãos; hora de escrever.

---

## 8. Triagem e o report

### Traduzindo o achado pro idioma do programa (CVSS, CWE, VRT)

Achar não basta; tem que **traduzir** pro idioma da plataforma, senão o triador rebaixa. (Isso tem post próprio: [Severidade, Impacto e Triagem](/posts/severidade-impacto-triagem/).)
- **CWE** é o catálogo de tipos de falha. Open redirect = **CWE-601**.
- **CVSS** é a nota de severidade (0–10). Aqui: **6.1**, vetor `AV:N/AC:L/PR:N/UI:R/S:C/C:L/I:L/A:N`. Em bom português: dá pra atacar pela rede (`AV:N`), é fácil (`AC:L`), não precisa login (`PR:N`), mas a vítima precisa clicar (`UI:R`) e o estrago cruza pra outro sistema (`S:C`). É o exemplo canônico de CWE-601.
- **VRT** é a taxonomia do Bugcrowd que define prioridade. Open Redirect "GET-Based" = **P4** (Low). P1 é crítico, P5 é informativo (não conta). Na NASA, pra entrar no Hall of Fame o report tem que ser **P1–P4**, validado e **aceito**; pra carta de reconhecimento, tem que ser também **corrigido**. (Guarda essa diferença, ela aparece no fim da história.)

### O report em si

Escrevi com o esqueleto do [report que paga](/posts/como-escrever-report-que-paga/): **risco ao negócio primeiro** (a manchete), passos do zero, PoC crua e reproduzível, e o **contraste dos irmãos** como prova de que não era intencional, não era "by design". Um relatório objetivo, com uma PoC bem feita, pro triador conseguir replicar a falha em poucos minutos. Detalhes que fizeram diferença:
- O brief (as regras do programa) mandava usar **`https://bugcrowd.com/`** como destino de PoC (não redirecionar pra terceiro qualquer). Troquei o `example.com`: o triador clica na URL de prova e cai direto no site da própria Bugcrowd.
- O brief aceita o **`curl` cru (request + 302)** como evidência → **print é opcional**. (Aliás, print da página de destino é inútil: depois do redirect a barra mostra o destino, não o `sso1.jpl.nasa.gov`. O valor do phishing tá no **link que a vítima clica**, não na barra pós-clique.)

<!-- imagem: raw/prints/print5-terminal.png (o curl -i no terminal: 302 + Location) -->

Esse foi o report, palavra por palavra, em inglês (o idioma do programa). Repara na ordem: primeiro o risco, depois o passo a passo, a prova crua e, fechando, os irmãos que validam.

<details markdown="1">
<summary>📄 Abrir o report completo, exatamente como foi enviado</summary>

~~~markdown
Title:    Open Redirect (unauthenticated) on JPL SSO — /cgi-bin/session/forward.cgi
Bug URL:  https://sso1.jpl.nasa.gov/cgi-bin/session/forward.cgi
Target:   https://nasa.gov (Web App)
VRT:      Unvalidated Redirects and Forwards > Open Redirect > GET-Based
Priority: P4

`/cgi-bin/session/forward.cgi` on JPL's SSO host performs an unauthenticated 302 redirect to any URL supplied in the `requested_uri` parameter, with no validation of the destination. Because the link is hosted on `sso1.jpl.nasa.gov`, the host JPL users authenticate on, it is a high-credibility phishing primitive: a genuine JPL URL that sends the victim to an attacker-controlled page.

**Business Impact**

An attacker sends a link that begins with `https://sso1.jpl.nasa.gov/...`. The victim trusts the JPL domain, follows it, and is silently redirected to an external page - for example a cloned JPL login that harvests their SSO credentials. The genuine NASA/JPL domain and valid TLS certificate make the lure far more convincing and erode user trust in JPL web properties.

**Steps to Reproduce**

1. In a browser, request the endpoint with a legitimate internal destination -> normal behavior, stays on JPL:
   `https://sso1.jpl.nasa.gov/cgi-bin/session/forward.cgi?requested_uri=https://jpl.nasa.gov/`
2. Change `requested_uri` to an external site (Bugcrowd, per program guidance):
   `https://sso1.jpl.nasa.gov/cgi-bin/session/forward.cgi?requested_uri=https://bugcrowd.com/`
3. Submit it in a new browser tab - the browser leaves `sso1.jpl.nasa.gov` and lands on `https://bugcrowd.com/`.

**Proof of Concept**

Unauthenticated request and response (no cookie or referer):
```
GET /cgi-bin/session/forward.cgi?requested_uri=https://bugcrowd.com/ HTTP/1.1
Host: sso1.jpl.nasa.gov

HTTP/1.1 302 Found
Server: Oracle-HTTP-Server
Location: https://bugcrowd.com/      <-- attacker-controlled destination is honored
```
Following the `Location` header lands the browser on `https://bugcrowd.com/` (HTTP 200).

**The same host validates this elsewhere (why this is a defect, not intended behavior)**

Two sibling forwarders on the same host take the same parameter and reject the external destination, redirecting to `https://jpl.nasa.gov`. Only `/session/forward.cgi` is missing the check:
```
GET /cgi-bin/session-rsa/forward.cgi?requested_uri=https://bugcrowd.com/       ->  302  Location: https://jpl.nasa.gov
GET /cgi-bin/session-heimdal/forward.cgi?requested_uri=https://bugcrowd.com/   ->  302  Location: https://jpl.nasa.gov
```

**Remediation**

Validate `requested_uri` against an allowlist of NASA/JPL hosts (the logic the sibling endpoints already use), or accept relative paths only. Reject absolute and protocol-relative URLs that resolve to external hosts.
~~~

</details>

> **Dica que vale pra qualquer report: use a IA a seu favor pra revisar antes de enviar.** Eu peço pra ela ler o rascunho **fingindo ser três pessoas diferentes**: (1) um **triador** — "essa severidade se sustenta? dá pra rebaixar pra P5? tem algo inflado?"; (2) um **bug hunter** — "essa PoC reproduz mesmo, só com o que tá escrito?"; (3) um **leitor** — "tá claro ou tá enrolando?". Cada papel pega um tipo de problema. Foi assim que cortei especulação que eu não tinha provado (tipo "dá pra encadear com OAuth"), que só **infla** e faz o triador desconfiar do report inteiro. A IA não escreve o report por mim, não confio nisso — mas como revisor cansativo, que lê o mesmo parágrafo de três ângulos sem reclamar, ela ajuda pra caramba.
{: .prompt-tip }

---

## 9. A espera, o Hall of Fame e a carta

Confirmei a falha na noite de 12 de junho e apertei o *submit* às 3h55 da manhã do dia 13. Daí em diante, o report andou pelos estados do Bugcrowd. Vale explicar cada um, porque é aqui que muita gente se perde:

| Data | Estado no Bugcrowd | O que significa |
|---|---|---|
| 13/06 | **New** | Report enviado, na fila do triador. |
| 15/06 | **Triaged** | O time do Bugcrowd reproduziu a falha (*"successfully validated... confirmed that it can be replicated"*) e encaminhou pra NASA. Passou no gate de validação: não foi rebaixado pra P5 nem fechado como duplicado. |
| 17/06 | **Unresolved** | Apesar do nome, é notícia boa: a NASA (o cliente) **aceitou**. A falha é real, é dela e entrou na fila de correção. E veio uma surpresa: nesse momento meu usuário, `laidler`, **já entrou pro Hall of Fame**, sem esperar o fix. |
| 17/09 | **Unresolved** (ainda) | Passado o prazo, numa checagem de rotina, a falha já não reproduzia mais. Avisei no report e pedi a atualização do estado. |
| 28/09 | **Resolved** | Corrigido. E, junto com a mudança de estado, veio a carta: *"Please accept this letter as a token of our appreciation for your efforts in detecting this vulnerability"*, com o PDF `VDP Letter of Recognition - laidler.pdf`. |
| 29/09 | **Carta atualizada** | A carta tinha vindo no nome do meu usuário. Pedi pra reemitirem com o meu nome, e chegou a `VDP Letter of Recognition - Matheus Laidler.pdf`. |

<!-- imagem: raw/prints/HOF2.png (Hall of Fame da NASA com o laidler) -->
<!-- imagem: raw/prints/carta-lor.png (a carta, versão "Matheus Laidler") -->

A carta vem com o timbre da sede da NASA, em Washington, e é assinada pelo *Senior Agency Information Security Officer* da agência, o responsável sênior de segurança da informação. Ela agradece por achar a falha e por seguir as regras do VDP na hora de reportar. Dinheiro, zero. Mas é uma carta da NASA, com o meu nome.

> **Dica que quase ninguém conta:** a carta sai com o seu *handle* (o nome de usuário da plataforma). Se você quer o seu nome de verdade nela, pra currículo ou LinkedIn, é só pedir no próprio report, com educação. Eu pedi e a versão nova chegou no dia seguinte.
{: .prompt-tip }

Repara nos tempos. O Hall of Fame veio **4 dias** depois do envio, porque só depende de a NASA aceitar. A carta veio **107 dias** depois, porque depende da correção, e correção de sistema legado de login entra na fila de quem cuida dele, não na sua. VDP é assim: a validação é rápida, o resto anda no ritmo do time do outro lado.

E por que esse post (e o vídeo) demoraram tanto pra sair? Porque, quando o report é aceito, o programa pede **90 dias** antes de qualquer divulgação pública, pra dar tempo de corrigir. Falar de uma falha aberta é entregar o mapa pra quem não devia. Eu, que escrevi a primeira versão deste texto achando que talvez nem virasse Hall of Fame, aprendi a parte da paciência na prática.

---

## Resumo da caçada

A cadeia, do nada até a carta:

```text
"deixa eu olhar a NASA"
   └─> Recon: subfinder (81k subs) + httpx (1.4k vivos) -> superfície quase toda CDN/gated
        └─> mirei o legado (CGI), onde sobrevive bug em alvo testado
             └─> gau veio fraco / Wayback CDX travou -> urlscan.io destravou (URLs com parametro)
                  └─> sso1.jpl.nasa.gov/cgi-bin/session/login.cgi (SSO/OAM da JPL)
                       └─> entendi o fluxo: SSO confia no resource_url pra te devolver pos-login
                            └─> tentei XSS na reflexao -> FALHOU (filtro <> e ", + bateria de evasao)
                                 └─> ...mas a reflexao mostrou forward.cgi em rsa/heimdal (esses validam)
                                      └─> /session/forward.cgi?requested_uri=externo -> 302 Location externo  ✅ OPEN REDIRECT
                                           └─> irmaos (rsa/heimdal) validam = prova de bug, nao "by-design"
                                                └─> tentei CRLF p/ escalar -> CGI.pm bloqueia (500) -> teto P4
                                                     └─> report -> Bugcrowd: TRIAGED ✅
                                                          └─> NASA aceitou (Unresolved) -> HALL OF FAME ✅
                                                               └─> NASA corrigiu (Resolved) -> CARTA DE RECONHECIMENTO ✅
```

| Vulnerabilidade | Impacto | Correção |
|---|---|---|
| Open Redirect não-autenticado (CWE-601) em `/cgi-bin/session/forward.cgi` | Phishing de alta credibilidade no host de login do SSO da JPL — link genuíno `*.nasa.gov` levando a página do atacante; abuso da marca por qualquer pessoa, sem login | Validar `requested_uri` contra allowlist `*.nasa.gov` (como os irmãos já fazem) ou aceitar só caminho relativo |

### Lições (pra quem tá aprendendo)

1. **Recon vence payload.** A falha não veio de um payload genial, veio de **achar o ponto certo**, um encaminhador esquecido num host de SSO.
2. **Teste que falha também ensina.** Tudo que "deu errado" (o XSS, o CRLF, o `session-rsa`) me contou como o servidor valida — e foi tentando o XSS que eu enxerguei o `forward.cgi`.
3. **Use o que você já sabe de sistemas parecidos.** Saber como CGI legado e SSO/OAM costumam funcionar me deu meia caçada pronta.
4. **O servidor não pode confiar no que o cliente manda.** O bug é o servidor confiando num parâmetro (`requested_uri`) que vem direto da URL, na mão de qualquer um.
5. **Não infle.** Cortei tudo que não provei. Report honesto e enxuto ganha do inflado.
6. **Bug modesto, jornada valiosa.** Open redirect é P4. Mas num host de login, bem provado e sem inflar, virou Hall of Fame e carta da NASA. E a metodologia que ele treina é a que, no próximo alvo, acha o grande.
7. **Paciência faz parte.** Hall of Fame em 4 dias, carta em 107. A validação é rápida; a correção anda no ritmo de quem corrige.

**Ferramentas usadas (e o porquê):** `subfinder` (achar subdomínios), `httpx` (ver o que tá vivo), `gau`/Wayback CDX (tentei p/ URLs arquivadas — fracas aqui), `urlscan.io` API (a que destravou), `curl` (o cavalo de batalha — quase todo teste foi `curl`), Burp (pra refazer e documentar as requisições), `nuclei` (scanner de falhas conhecidas — útil noutras partes, mas não acha bug de lógica como esse).

### Referências
- OWASP — Unvalidated Redirects and Forwards Cheat Sheet
- MITRE CWE-601 (Open Redirect) e CWE-113 (CRLF / Response Splitting)
- ProjectDiscovery docs (subfinder, httpx, nuclei) · urlscan.io API
- Bugcrowd VRT (Vulnerability Rating Taxonomy)
- [NASA Vulnerability Disclosure Policy](https://www.nasa.gov/vulnerability-disclosure-policy/)

---

## Considerações finais & ética

Tudo aqui foi dentro do programa, com PoC mínima (redirect pra `example.com`/`bugcrowd.com`/o meu próprio blog, destinos benignos), sem login, sem dado de ninguém, sem persistência. E só publiquei depois do **Resolved** e do prazo de 90 dias: contar o caminho de uma falha que ainda tá aberta é entregar o mapa pra quem não devia. Teste que muda estado (escrita, exploit) eu faço com o dedo no freio e dentro das regras do programa. A ideia é proteger; quebrar coisa dos outros não tem graça nenhuma.

Open redirect não é o bug mais sexy do mundo, e quando escrevi a primeira versão deste texto eu nem sabia se eu ia postar mesmo ou não. Virou hall of fame e reconhecimento junto, tiveram bons ensinamentos na exploração e deu um exemplo real de report pro blog, então acho que compensa postar sim. 

Até porque o que mais vale mesmo aqui é reler esse caminho: entender o fluxo e mapear a superfície, falhar no XSS e perceber o encaminhador na linha de baixo, testar todos eles antes de ir pra próxima, tentar escalar com o CRLF, respeitar o "não" e já garantir o report. Tem a hora certa de tentar e parar. 

O maior valor deste post não esta no tamanho da falha, mas no todo e na mentalidade. Até porque, uma P4 num programa VDP desses é melhor do que não ter nada ou um duplicado, e vai ganhar exatamente as mesmas recompensas se fosse uma falha crítica. Essa postagem foca no trabalho da musculatura de um hunter, e é esse músculo que você vai levar pro próximo alvo. A cada prática e cada acerto desse vai ficando mais desenvolvido, então quem só copia o passo a passo sem entender o **porquê** de cada coisa, não aprende nada por isso.

Bons estudos e happy hacking! 🔒🛰️

> Dúvida, correção ou "isso tá errado, matheus" — comenta abaixo pelo GitHub.
{: .prompt-tip }
