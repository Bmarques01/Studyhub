# Studyhub — guia para o Claude

Plataforma pessoal de estudos da **Bruna** (Django + JavaScript puro + SQLite), feita para uso local,
só por ela. Repositório: https://github.com/Bmarques01/Studyhub

## Quem é a usuária e como trabalhar com ela

- Bruna cursa **Ciência da Computação na Unisinos** e faz **pós em Cloud Computing**. É **iniciante em
  programação**: o projeto também é para ela aprender. Converse em **português**, com linguagem simples,
  e explique o "porquê" das decisões técnicas sem jargão desnecessário.
- Ela decide o produto. Para funcionalidades grandes, **proponha antes de codar** (com um esboço e 2 a 4
  perguntas objetivas, com uma recomendação). Para ajustes pequenos e pedidos claros, faça direto.
- **Depois de cada entrega:** rodar os testes, fazer commit (mensagem em português) e `git push`.
  Lembrar a Bruna de dar **Ctrl + F5** (o navegador guarda CSS/JS antigos).
- **Não mexer no Kanban nem no diário de bordo** dos projetos: a Bruna atualiza ela mesma (quando o Claude
  também atualizava, os cartões e as entradas ficavam duplicados). O Studyhub é o `Projeto` de **id 1**
  (o Time Tracking, outro projeto dela, é o id 2).
- **Dados pessoais nunca vão para o repositório público**: `db.sqlite3`, `backup/` e `dados/` estão no
  `.gitignore`; os dados viajam só pelo repositório privado (ver "Dados entre computadores"). Scripts que
  mexem nos dados dela (ex.: preencher cartões, marcar situações da grade) rodam via `manage.py shell` e
  não são commitados.

## Rodar em um computador novo (Windows)

```powershell
git clone https://github.com/Bmarques01/Studyhub.git
cd Studyhub
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe manage.py migrate
.\.venv\Scripts\python.exe manage.py createsuperuser  # a conta para entrar (a Bruna digita a senha)
.\.venv\Scripts\python.exe manage.py receber_dados    # traz os dados do repositório privado
.\.venv\Scripts\python.exe manage.py runserver
```

Abrir http://127.0.0.1:8000.

## Conta (login)

- Todas as páginas exigem login: `LoginRequiredMiddleware` do Django em `config/settings.py`
  (`LOGIN_URL = 'entrar'`). Telas do próprio Django: `/entrar/`, `/sair/` (só POST, botão no menu),
  `/conta/senha/` (`contas/views.py`); templates em `templates/registration/`.
- **Sem cadastro aberto**, de propósito (é para ir para a internet). A conta da Bruna é criada com
  `manage.py createsuperuser` em cada computador: as contas **não** vão no `enviar_dados` (o app `auth`
  fica fora de `APPS`).
- **Cadastro só por convite** (app `contas`): a administradora (`is_superuser`) cria convites em
  `/conta/convites/` (link "convites" na caixa da usuária; para as outras contas a página dá 404). `Convite`
  = código aleatório (`secrets.token_urlsafe`), "para quem", vale 7 dias e **uma** conta (`usado_por`/
  `usado_em`; marcado como usado com um `update` condicional, para dois envios não criarem duas contas).
  `/convite/<codigo>/` é aberto (`@login_not_required`), tela sem menu como a de entrar
  (`templates/registration/cadastro.html`), `UserCreationForm` + "como quer ser chamada" (`first_name`).
  A conta nova ganha perfil + categoria "Ciência da Computação" (graduação) com a grade ligada
  (`preparar_conta_nova`) e já entra logada. Convites **não** vão na sincronização (apontam para contas).
  Falta: limite de gasto de IA por mês para as outras contas.
- **Várias contas, cada uma só vê o que é dela** (`config/donos.py`). Os models "de cima" têm `dono`
  (Categoria, Projeto, Caderno, Evento, Grade, SessaoPomodoro, Geracao); `Perfil` é 1 por conta
  (`usuario`, `Perfil.de(usuario)`). Todo model com dados declara `CAMINHO_DO_DONO` (ex.:
  `'disciplina__categoria__dono'`) e usa `objects = DoUsuarioManager()`. **Regra:** toda consulta numa view
  passa por `Model.objects.do_usuario(request.user)`, inclusive no `get_object_or_404` (id de outra conta →
  404). Formulários com lista de escolha (disciplina, tópico...) ou que criam item "de cima" herdam
  `SoDoUsuario` e recebem `usuario=request.user` (filtra as escolhas e põe o dono). Funções de apoio
  que listam coisas recebem `usuario` (ex.: `opcoes_de_disciplina(usuario)`, `memoria.para_revisar(usuario,
  ...)`, `calculo.pontos_fracos(usuario)`, `custo_do_mes(usuario)`). Model novo com dados → `dono` ou
  `CAMINHO_DO_DONO` + entra no `config/test_isolamento.py` (outra conta tenta abrir/editar/apagar → 404).
  As migrações `00xx_dono` deram os dados antigos à primeira conta de administradora (`config/migracoes.py`).
- A sessão dura 60 dias e se renova a cada página (`SESSION_SAVE_EVERY_REQUEST`), para não cair no meio
  de um pomodoro.
- Testes: os apps importam `TestCase` de `config/testes.py`, cujo cliente entra numa conta de teste
  sozinho; `self.usuario` é essa conta (criar dados com `dono=self.usuario`, fora de métodos use
  `conta_de_teste()`). Teste novo → usar esse `TestCase` (o `config/tests.py` usa o do Django para testar
  o login).

## Dados entre computadores (sincronização)

O código fica no repositório **público** `Studyhub`; os **dados** ficam no repositório **privado**
`Bmarques01/Studyhub-dados` (config `DADOS_REPO` em `config/settings.py`, clonado em `dados/`, que está
no `.gitignore`). Lógica em `dashboard/sincronizacao.py`:

- `manage.py enviar_dados` — ao terminar de estudar: exporta o banco para `dados/studyhub.json`
  (dumpdata dos apps), commit e push. Recusa se o GitHub tiver dados mais novos que este computador ainda
  não recebeu (`--forcar` passa por cima).
- `manage.py receber_dados` — ao sentar em outro computador: puxa e substitui o banco local. Recusa se
  houver mudanças locais não enviadas, ou se for um computador novo que já tem dados (`--forcar`).
- A versão que cada computador conhece fica em `dados/.git/studyhub-ultima-versao`.
- O pomodoro em andamento fica no `localStorage` do navegador e não é sincronizado.
- `manage.py fazer_backup` continua existindo para um backup avulso em `backup/`.
- Ids são preservados (o Studyhub continua sendo o projeto 1).
- O dono vai no JSON pelo **nome** da conta (`use_natural_foreign_keys`); ao receber, tudo vira da conta
  de administradora daquele computador (`para_esta_conta`, aceita também arquivos antigos sem dono) e a
  comparação de "mudanças locais" ignora os campos de dono (`sem_donos`).
- A lista de apps exportados é `APPS` em `dashboard/sincronizacao.py` (o `fazer_backup` usa a mesma).
  **App novo com dados → entra nessa lista.** Antes de usar o outro computador depois de uma mudança
  de código: `git pull`, `pip install -r requirements.txt`, `migrate` e só então `receber_dados`
  (um computador com código antigo enviaria um JSON sem as tabelas novas e apagaria esses dados).
- **Nunca** colocar dados pessoais no repositório público (inclui o Time Tracking, que tem dados da empresa).

## Comandos

- Testes: `.\.venv\Scripts\python.exe manage.py test` (todos devem passar antes de cada commit)
- Conferir migrações: `manage.py makemigrations --check --dry-run`
- No Git Bash: `.venv/Scripts/python.exe manage.py ...`

## Estrutura (apps Django)

| App | O que faz |
|---|---|
| `dashboard` | Página inicial: horas hoje/semana/mês, meta semanal (`Perfil`), sequência, gráfico, calendário, próximos eventos, tempo por disciplina/projeto, resumo dos projetos ativos (progresso, fazendo, feito no período, tempo, último diário), constância (quadrados dos dias do período + resumo). **Filtro de período** (`periodos.py`: esta semana / semana passada / este mês / mês passado, guardado na sessão) muda gráfico (período × anterior), calendário, disciplinas, constância e projetos; cards do topo, meta e próximos ficam fixos. Filtro `horas` em `templatetags/tempo.py`. Comandos `fazer_backup`, `enviar_dados`, `receber_dados`. |
| `pomodoro` | `SessaoPomodoro` (minutos + disciplina/tópico **ou** projeto/funcionalidade). Página do relógio e endpoint `registrar/` (JSON). |
| `estudos` | `Categoria` (tipo: graduação → semestres letivos "2026/2", pós → módulos, outro → sem divisão) → `Periodo` → `Disciplina` (cor, notas GA/GB) → `Topico`. Página de cada disciplina com estatísticas e notas. Modo leitura + lápis por categoria para editar. |
| `calendario` | `Evento` (prova, trabalho, entrega, outro), visão do mês e "próximos". |
| `curso` | `Grade` + `DisciplinaGrade` (situação, pré-requisitos, nota final). % concluído por carga horária, mapa da grade, liberadas/travadas. Grade de CC da Unisinos em `grade_cc_unisinos.py`, importada por `importacao.importar_grade_cc(usuario)` (comando `importar_grade [--usuario nome]`). **Planejador** (`/curso/planejador/`, `planejador.py`): plano **recalculado a cada visita** (não é guardado), guloso semestre a semestre a partir do próximo letivo (ou do atual, se nada está "cursando"): primeiro as fixadas, depois as pendentes com pré-requisito cumprido antes, oferecidas naquele letivo e que cabem em `Grade.horas_por_semestre` (padrão 320h), preferindo a corrente de pré-requisitos mais longa; vagas de optativa (80h)/transversal (40h) que faltam preenchem as sobras (com `Grade.transversal_no_intensivo`, as transversais saem dos semestres e aparecem em "fora dos semestres"). Na vaga, "escolher" (`escolher_vaga`) fixa uma optativa/transversal de verdade naquele semestre (as horas dela deixam de virar vaga); na janela, "tirar do plano" a devolve à vaga. Oferta (`regra_de_oferta`): 1º e 2º semestres da grade sempre; depois ímpares no /1 e pares no /2; exceção por disciplina em `DisciplinaGrade.oferta`. Arrastar (ou a janela) grava `semestre_planejado` (fixada ●; num letivo que já passou é ignorada); fixadas fora das regras ganham avisos ⚠. "E se" com 240/320/360/400h; formatura prevista também na página do Curso. |
| `projetos` | `Projeto` (tipo pessoal/trabalho, data de início e fim) → `Funcionalidade` (Kanban: backlog/a_fazer/fazendo/feito; tipo; prioridade; estimativa) → `Tarefa` (checklist); `EntradaDiario` (devlog). Arrastar e soltar salva coluna e ordem. |
| `cadernos` | `Caderno` (capa, papel, fonte, cores; disciplina opcional) → `Pagina` (conteúdo em **Quill Delta JSON**, nunca HTML; salvamento automático). Página tem `tipo`: **escrita** ou **material** (guia pronto em HTML, ex.: feito pelo Claude, colado ou enviado como arquivo). O material roda num `iframe` com `sandbox="allow-scripts"` (sem `allow-same-origin`) servido por `paginas/<id>/material/` com CSP `sandbox` (isolado mesmo se aberto direto); o editor vira o bloco de anotações. Uma "ponte" injetada no `<head>` troca o `localStorage` (bloqueado no sandbox) por um que avisa o Studyhub via `postMessage` → salvo em `Pagina.armazenamento` (ex.: aulas marcadas como estudadas). |
| `flashcards` | `Flashcard` (disciplina obrigatória, tópico opcional, frente/verso + memória do FSRS) → `Revisao` (nota 1–4, duração). `memoria.py` faz a ponte com a biblioteca `fsrs` (sem fuzzing, para o intervalo do botão ser o real) e monta a fila: vencidos primeiro, depois novos até `Perfil.flashcards_novos_por_dia` (20). `importacao.py` lê o texto colado (`F:` / `V:`). Tela inicial = uma caixa por disciplina (agrupadas por categoria · período; aparecem as do período atual, mesmo vazias, e as antigas só se tiverem cartões) → página da disciplina (`disciplina/<id>/`) com um bloco por **baralho**, que é o próprio `Topico` da disciplina (criar baralho = criar tópico). Janela "+ novo" (`_novo.html`): cartão / colar vários / baralho. Revisão de tudo, de uma disciplina ou de um baralho (`?topico=`), por JSON (`revisar/proximo/`, `<id>/responder/`) com atalhos espaço e 1–4. Tempo de revisão só conta se a Bruna ligar um pomodoro. |

| `questoes` | `Questao` (disciplina obrigatória, tópico opcional; tipo **múltipla** → `Alternativa` com `correta`, **vf** → `resposta` "V"/"F", **aberta** → `resposta` esperada e a Bruna diz se acertou) → `Questionario` (ids sorteados em JSON, na ordem; `topicos` M2M + `sem_topico`: marcar vários tópicos, nenhum = disciplina inteira; botão "praticar" em cada bloco de tópico) → `Resposta` (acertou, resposta dada). Escrever no formulário (`nova/`, "salvar e escrever outra") ou **importar** colando/enviando `.txt` no formato `P:` / `A) ... *` / `R:` / `E:` (`importacao.py`, prévia antes de salvar, com o "pedido pronto" para o Claude). Questionário server-side em 3 momentos na mesma página (pergunta → correção `?ver=` → resultado), só aceita a resposta da questão da vez; atalhos A–H, V/F, S/N, Enter. "Refazer as erradas" cria um questionário novo. Usa as caixas do `flashcards.css`. "+ disciplina" (janela) cria a disciplina pela mesma função das Estudos (`salvar_nova_disciplina`) e já abre a página dela. **Caderno de erros** (`erros.py`, `/questoes/erros/`, item "Erros" do menu): `Erro` (1 por questão: motivo, anotação, última resposta errada, `vezes`, `origem` — vazia = questionário —, `dominado_em`). `registrar_erro` é chamado no `responder` quando ela erra (errar de novo uma dominada a devolve para a lista); a migração 0003 trouxe as respostas erradas antigas. Na correção: "por que errou?" (teclas 1–4) + anotação; acertou uma que estava nos erros → oferece "dominei". Página: filtro por disciplina, tópicos mais errados (barras) e motivos, "revisar" (questionário com `de_erros=True`, por disciplina ou tópico), dominados à parte. "+ erro" (questão de prova/lista de fora) vira questão **aberta** no banco + `Erro` com origem. Os nomes das URLs do caderno contêm "erro" (o menu usa isso para marcar "Erros"). |
| `ia` | **Gerar questões e flashcards com o Claude** (`/ia/gerar/`, botão "✦ gerar com IA" nas Questões e nos Flashcards, com `?disciplina=&topico=&so=questoes|flashcards`). Material: PDF dos slides (vai inteiro como `document` base64, máx. 20 MB), `.txt`/`.md` ou texto colado — **não é guardado**. `gerador.py`: Opus 5.5 (`claude-opus-5-5`, effort medium, streaming, `fallbacks="default"` com beta `server-side-fallback-2026-07-01`), resposta em JSON com esquema (`output_config.format`), convertida para o **texto da importação** (`P:`/`A)`/`R:`/`E:` e `F:`/`V:`; campos numa linha só e "· " na frente do que pareceria marcador). `Geracao` guarda o texto até a revisão, tokens, `custo` (tabela `PRECOS`, US$/milhão) e `erro` (resposta cortada/recusada: guarda o custo também). Revisão (`gerar/<id>/`): texto editável + prévia (`questoes/_previa.html`), "atualizar prévia" e salvar uma vez só por tipo. Custo do mês + últimas gerações na tela de pedir. Chave em `.env` (`ANTHROPIC_API_KEY`, lido com `python-dotenv`; modelo em `.env.exemplo`). Testes trocam `ia.gerador.pedir_ao_claude` por uma resposta falsa (não gastam créditos). **Dois modos** (`IA_MODO` no `.env`, `gerador.modo()`): `assinatura` (padrão) roda o **Claude Code** do computador (`ia/assinatura.py`: `claude -p --output-format json --json-schema ... --system-prompt ... --restricted --tools Read|""`, pedido pelo stdin, PDF numa pasta temporária que é o `cwd`, ambiente **sem** `ANTHROPIC_API_KEY` senão ele usaria a API) e gasta o limite do plano da Bruna; o programa é achado em `CLAUDE_CAMINHO`, no PATH ou na extensão mais nova do VS Code. A resposta vira um objeto "com cara" de mensagem da API, então `ler_resposta`/`extrair_html` servem aos dois. `Geracao.via` = api/assinatura (assinatura: custo 0, telas mostram "pela assinatura"). `api` é o modo para servidor (a assinatura não pode ser usada num site no ar). **Resumo no caderno** (`Geracao.tipo='resumo'`, `ia:resumo` = `resumo/<caderno_id>/`, janela "✦ resumo com IA" na lateral do caderno): o Claude escreve um **guia em HTML** (sem esquema; `SISTEMA_RESUMO` define o visual escuro rosa/lilás, índice com "estudado" no localStorage, "Teste-se" em `<details>`), `extrair_html` corta o que vier fora do `<!DOCTYPE>…</html>`, e vira **página de material** (título = `<title>`, `Geracao.pagina`); detalhe curto (~US$ 0,20, ~1 min) ou completo (`MAX_TOKENS_RESUMO` 64 mil, alguns minutos). Botão "✦ questões e flashcards" em cada página do caderno → `ia:gerar?pagina=ID`: o material é `texto_da_pagina` (escrita: o texto; material: o texto do guia sem script/style + as anotações). |
| `desempenho` | **Onde melhorar** (`/melhorar/`, item do menu + bloco "onde melhorar" no dashboard com os 3 tópicos mais fracos). Sem tabelas: `calculo.py` lê `Resposta` (acertou) e `Revisao` (lembrou = nota > 1) por disciplina/tópico, só as últimas `JANELA` (20) de cada tópico; domínio = média de questões e flashcards; menos de `MINIMO` (5) = "poucos dados"; situação < 60 "precisa de atenção", < 80 "quase lá", senão "indo bem" (símbolo + texto); setinha ▲▼ compara com as 20 anteriores (±10 pontos). Botões praticar (questionário de 10 do tópico), revisar (flashcards do tópico) e erros pendentes. Arredonda 0,5 para cima (`arredondar`). |
| `contas` | Troca de senha, **convites** (`Convite`) e o **cadastro pelo convite** (ver "Conta (login)"). |

Compartilhado: `templates/base.html` (menu lateral, mensagens, mini pomodoro), `templates/componentes/icone.html`
(ícones SVG por nome), `static/css/base.css` (paleta e componentes), `static/js/editar.js` (edição inline
`.editavel` / `.modo-ver` / `.modo-edicao`), `static/js/pomodoro-motor.js` e `pomodoro-mini.js`.

## Pomodoro (a parte mais delicada)

- **Motor** (`static/js/pomodoro-motor.js`) roda em **todas as páginas** e guarda o estado em
  `localStorage` (`pomodoro-estado`, `pomodoro-tempos`, `pomodoro-escolha`). O tempo é calculado pelo
  relógio (`Date.now()`), não por contagem — por isso continua ao trocar de página ou fechar a aba.
- Telas só **escutam** o motor (`Pomodoro.ouvir`): a página do pomodoro e o **mini pomodoro** no canto das
  outras páginas.
- Regras combinadas com a Bruna:
  - Só **foco e pausa** (sem pausa longa) + **meta de ciclos** ("ciclo 2 de 4").
  - **Automático**: ao fim do foco toca o sininho (3x) e a pausa começa sozinha; ao fim da pausa, o foco.
    Para quando a meta de ciclos é batida.
  - **"Ainda no foco?"** 1 min antes do fim: +5, +15, seguir sem limite (conta "+mm:ss") ou fazer a pausa.
  - **Encerrar** antes do tempo: salva os minutos feitos (≥ 1), conta como ciclo e para (não emenda pausa).
  - Em segundo plano o navegador só confere o relógio ~1x/min: o próximo bloco começa **a partir do fim
    previsto** do anterior. Só espera a Bruna ("pronta pra começar") se a pausa inteira já tiver passado.
  - Várias abas não registram a mesma sessão (`blocoId`). Som só toca depois de um clique na página
    (limitação do navegador); por isso também há notificação do sistema.
  - Som entre abas: só a aba que percebe o fim do bloco toca. Se ela não pode (sem clique), grava
    `somPendente` no estado e qualquer aba liberada toca no próximo `tick` (vale 2 min). O mini mostra
    "🔇 som bloqueado · clique para ativar" quando a página ainda não tem permissão de som.
  - **Ruído** (branco / rosa / marrom + volume, em `pomodoro-ruido`): gerado no motor (buffer de 8 s em
    loop, sem arquivo de áudio), toca **só com o foco rodando**. Controles na página do pomodoro e botão
    no mini. Ao trocar de página o navegador corta o som: volta no primeiro clique (o mini avisa "ruído
    parado"). Com várias abas, só a "dona" toca (`pomodoro-ruido-aba`, renovada a cada segundo).

## Visual (decidido com a Bruna)

- Rosa com pegada tech: variáveis no topo de `static/css/base.css` (`--rosa-forte #e0609a`, `--lilas #a77bf3`,
  `--degrade`...), fundo quadriculado rosa, fontes **Space Grotesk** (texto) e **JetBrains Mono** (logo,
  números, rótulos `// assim`). Logo `> studyhub_` com cursor piscando.
- Sem emojis no menu e na saudação do dashboard. Menu lateral; "em breve" para o que ainda não existe.
- **Cores de gráficos e estados são validadas** para daltonismo (script `validate_palette.js` da skill
  dataviz). Paletas em uso: semana atual `#e0609a` × passada `#8f6fd8`; mapa de calor
  `#f093bb, #e0609a, #bf3f7c, #8c2a5c`; eventos prova `#d64f8f`, trabalho `#6250d6`, entrega `#c98500`,
  outro = bolinha vazada; grade concluída `#c2417f`, compensada `#ee8fb7`, cursando `#5b4bd0`.
  Estados sempre com ícone/texto além da cor.
- **Modo escuro** (só pelo botão lua/sol na caixa da usuária; `static/js/tema.js`, escolha em
  `localStorage["tema"]`; uma linha no `<head>` do `base.html` e do `login.html` aplica antes de desenhar):
  `:root[data-tema="escuro"]` só troca os valores das variáveis do topo do `base.css`. Paleta tirada do
  **wallpaper da Bruna**, com o **rosa escuro como protagonista** (ela pediu): fundo ameixa-rosado `#1c0820`
  com brilho rosa forte no canto de baixo e lilás fraco no de cima (`[data-tema="escuro"] body`), cartões
  `--branco: #2a0c30`, texto `#fbe9f6`, `--rosa-forte #e83aa8`, `--lilas #b04be0` (só detalhe). Por isso **nada de cor escrita direto no CSS**: usar as
  variáveis (`--texto-suave`, `--apagado`, `--alerta`, `--sucesso`, `--roxo-texto`, `--fundo-alerta/-lilas/
  -neutro/-aviso/-suave`, sombras com `rgb(var(--sombra-rgb) / 0.2)`; campos de formulário com
  `background: var(--branco)`, senão o navegador põe cinza). Texto sobre rosa/degradê usa
  `--sobre-cor` (sempre branco; `--branco` vira escuro no escuro). `.sempre-claro` devolve a paleta clara
  (folhas e capas dos cadernos são "papel"). Paletas do escuro validadas no fundo `#2a0c30` (no fim de cada
  CSS), todas passando: par principal rosa `#e83aa8` × azul-lavanda `#5c86ff` (semana atual × anterior,
  errada × certa, prova × trabalho; entrega `#c98500`); calor `#9a2a78, #c23a92, #e858ad, #f7a3cf`;
  grade `#9b3fc2 / #e8589f / #5c86ff`; notas `#e83aa8, #c98500, #5c86ff, #3a9f6a`.

## Convenções de código

- Nomes de variáveis, funções, models e URLs **em português**. Comentários curtos e didáticos (a Bruna lê
  o código para aprender).
- Texto que vem do usuário vai para a página com `textContent` (JS) ou autoescape (templates); dados para
  o JS via `json_script`. POST com CSRF; redirecionamentos com `url_has_allowed_host_and_scheme`.
- Números em atributos/CSS: `floatformat:'1u'` e `|unlocalize` (o site está em pt-br, que usa vírgula).
- Cada funcionalidade nova vem com testes em `tests.py` do app.

## Armadilhas já encontradas

- Em consultas com `annotate(Count/Sum)`, o Django **ignora o `Meta.ordering`**: usar `order_by` explícito.
- `{% firstof ... as x %}` guarda **texto**, não o objeto: usar `{% with x=a|default:b %}`.
- Scripts de página que usam o motor do pomodoro precisam de `defer` (o motor também é `defer`).
- O `runserver` se reinicia sozinho quando um arquivo muda, mas, se vários arquivos mudam no mesmo segundo,
  ele pode carregar um deles pela metade (ex.: `NameError` de uma função que existe no arquivo). Depois de
  editar vários `.py` de uma vez, **reiniciar o servidor** da Bruna.
- No Git Bash do Windows, heredocs longos com aspas às vezes quebram: escrever o script num arquivo
  temporário e rodar com `python arquivo.py`. `Set-Content` do PowerShell grava com BOM.

## Como testar no navegador (para mudanças de interface)

Os testes de Django não pegam erros de JavaScript. O que funcionou bem: um banco de **demonstração**
separado (settings que importa `config.settings` e troca `DATABASES`), `runserver 8001 --noreload`
(reiniciar após mudar templates), Edge headless com `--remote-debugging-port` e um script Node que fala o
DevTools Protocol pelo `WebSocket` nativo: clicar, digitar (`Input.insertText`), trocar `Date.now` para
"adiantar o relógio" do pomodoro e tirar prints (`Page.captureScreenshot`). Desligar o cache
(`Network.setCacheDisabled`) para não ver CSS antigo. Nunca testar no banco real da Bruna.

## Próximos passos

1. **IA (continuação)**: no caderno de erros, um botão "virar flashcard". Reaproveitar `ia/gerador.py`
   (e ler a skill `claude-api` antes).
2. **Deploy na AWS** (combinado: o Time Tracking — projeto id 2 — fica **só no computador**, não vai para
   a nuvem). Falta: configurações de produção (SECRET_KEY/DEBUG/ALLOWED_HOSTS por variável de ambiente,
   HTTPS), gunicorn (com `--timeout` alto: a geração com IA pode levar ~2 min), arquivos estáticos, backup do
   banco no S3, limite de tentativas de login, `ANTHROPIC_API_KEY` e `IA_MODO=api` como variáveis de ambiente
   no servidor (lá não há Claude Code nem assinatura).
3. **Atividades complementares** (100h, com limite por modalidade) no app `curso`; no planejador, botão
   "começar semestre" (marca as planejadas como cursando e cria em Estudos).
4. Projetos: versões/changelog e integração com o GitHub.
