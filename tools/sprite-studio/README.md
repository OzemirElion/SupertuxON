# SupertuxON Sprite Studio 2.0

Editor independente de animações para arquivos reais `.sprite` do SuperTuxON.
Não precisa compilar ou executar o jogo para editar as sprites.

## Windows: gerar o executável

Pré-requisito de build: Python 3.10+ de 64 bits, com Tkinter, e acesso à internet
para instalar as dependências. No PowerShell, dentro desta pasta:

```powershell
powershell -ExecutionPolicy Bypass -File .\build_windows.ps1
```

O script cria um ambiente virtual local, instala Pillow e PyInstaller, executa os
testes e gera `dist\SupertuxON-SpriteStudio.exe`. O executável é autocontido:
depois de construído, pode ser usado sem instalar Python. Ele abre os dados do
jogo a partir da pasta do projeto; não incorpora as imagens do SuperTux.

Para executar diretamente com Python, sem gerar o EXE:

```powershell
py -3 -m pip install -r requirements.txt
py -3 sprite_studio.py
```

## Fluxo de trabalho

1. Abra `data/images/creatures/puff/puff.sprite` na árvore de dados do projeto
   (ou qualquer outro arquivo .sprite compatível).
2. Filtre por `walk` e selecione `small-walk-right` ou `big-walk-right`.
3. Reproduza a animação, pause, avance quadro a quadro e ative "Quadro anterior"
   para comparar a pose anterior na mesma âncora.
4. Arraste um quadro na faixa inferior ou use os botões Mover para reordenar.
   É possível também duplicar, excluir, adicionar e substituir quadros.
5. Ajuste FPS, repetições, quadro de retorno e hitbox; clique em Aplicar.
   A caixa verde representa a hitbox / âncora definida no arquivo. Arraste
   a caixa para ajustar X e Y em relação à imagem (a ação inteira).
   Os valores de recorte X/Y/W/H selecionam pixels do PNG original.
   Deslocamento individual de pixels cria uma nova imagem mantendo suas
   dimensões; se cortar pixels visíveis, o editor pede confirmação.
6. Salve e reabra o jogo usando essa mesma árvore de dados. Não é necessário
   recompilar C++ para mudanças puramente de sprite.

O modo "Repetir prévia" ignora o limite de repetições da ação. Desmarque-o
para respeitar o limite configurado no arquivo; "auto" preserva a ausência
de uma regra de repetição explícita e seu comportamento real depende do jogo.

## Compatibilidade e proteção

- `images` (PNGs individuais) e `regions` (recortes de atlas).
- Prévia de `clone-action`, `mirror-action` e `flip-action`; use "Ir para
  origem" para editar os quadros compartilhados. A edição na origem afeta as
  ações que dependem dela. Ações herdadas são somente leitura nesta versão.
- `surfaces` e campos desconhecidos são preservados; não há prévia de surfaces.
- As imagens originais não são sobrescritas: importações e deslocamentos
  produzem PNGs em `editor-imports/` apenas ao salvar.
- O arquivo .sprite recebe backup automático (.bak-...) ao ser modificado.
  Se o arquivo mudou externamente, o editor recusa sobrescrevê-lo. Salvar
  cópia exige um novo nome na mesma pasta, para manter caminhos relativos.
- Desfazer/refazer atua nas alterações do documento durante a sessão. Não
  apaga PNGs já gravados por um salvamento anterior.
- A prévia não reproduz colisões, tinturas de power-up, estados físicos ou
  mudanças de ação determinadas pelo código C++. Teste esses fatores no jogo.
  Não há editor gráfico completo do atlas ou criação de ações novas nesta versão.
- Antes de enviar alterações ao Git, confira `git status`, inclua os novos
  PNGs utilizados e não inclua os backups temporários.

## Testes

```powershell
py -3 -m unittest discover -s tests -v
```

O editor foi desenvolvido e testado no Linux sem display: o modelo foi
validado com fixtures e com as 266 ações de Puff, incluindo todos os quadros
referenciados. O executável e a interface visual ainda precisam ser
validados em uma sessão gráfica do Windows.


## Rig 2D — nova área de produção (primeira versão)

O botão **Rig 2D** abre um editor independente da janela tradicional. O projeto
de rig (.rig.json) é autocontido: as camadas PNG são armazenadas nele, sem
copiar/alterar o arquivo .sprite de origem. Toda a renderização é local, sem
serviços de geração de imagens e sem novas dependências.

### Montagem do modelo

1. Abra o `puff.sprite` no editor principal e selecione um quadro de arte
   do personagem. Na janela Rig 2D, escolha **Recortar quadro aberto** para
   isolar uma parte com um polígono, ou **Importar PNG** para uma camada
   transparente que já foi preparada. Use partes da arte própria do Puff,
   e não da referência. Repita para torso, cabeça, asas, pernas e pés.
2. Os recortes mantêm a posição original no canvas. PNGs independentes
   começam no centro. Edite o pivot (coordenadas da peça), X/Y e ângulo
   de repouso, e selecione a camada-pai. Ao aplicar um novo pai/pivot,
   o programa preserva a pose de montagem (não os keyframes existentes).
   A lista de camadas segue ordem fundo → frente.
3. Defina tela e hitbox. Para Small Puff, o padrão é 64 × 64 e
   (16, 26, 32, 32). Para outras formas, ajuste os valores conforme a
   dimensão real dos PNGs. A linha horizontal representa a base da hitbox.
4. Salve o projeto .rig.json antes de começar a animar.

O recorte por polígono é uma ferramenta de preparação, não segmentação
automática. Partes sobrepostas/ocultas podem precisar de retoques manuais em
um editor gráfico para evitar buracos quando as articulações se afastarem.
O primeiro modelo mestre editável do Small Puff está disponível em
`models/puff-small.rig.json`. É uma montagem inicial a ser validada visualmente,
não uma substituição automática dos sprites do jogo.

### Animação e comparação

- Crie uma ação ou duplique outra. Na aba de montagem, os deslocamentos
  de keyframes não são aplicados. Em **Animar**, selecione um quadro e uma
  camada. Edite X/Y, ângulo em graus (positivo = horário), opacidade
  (0–1), ou arraste o pivot. Grave o keyframe. As coordenadas da pose
  são deslocamentos locais somados à montagem; filhos acompanham os pais.
- A timeline mostra losangos nos quadros-chave da camada selecionada.
  A linha laranja indica o quadro de retorno, indexado a partir de 1.
  Interpolação linear de posição/opacidade e pelo menor arco de rotação;
  na parte repetida da ação, interpola também a volta ao início do ciclo.
  Para uma ação finita de uma repetição, mantém a pose final.
- Abra `data/images/creatures/tux/tux.sprite` como **referência** e
  selecione a ação. Compare por fase do movimento ou por tempo de
  reprodução. **Usar tempos** copia FPS, número de entradas, retorno
  e repetições para a ação do rig, sem copiar imagens ou keyframes.
  Se houver keyframes fora do novo intervalo, a alteração é recusada.
- A referência permanece somente leitura. Use-a para estudar cadência,
  fase de apoio dos pés e coordenação dos membros. Crie poses do Puff
  próprias, com sua anatomia. A montagem não usa captura automática
  de movimento, inverse kinematics, deformação de malha ou retopologia.
  Ajuste os contatos e as poses manualmente.
- Desfazer/refazer registra alterações do projeto; exportações e projetos
  gravados não são apagados automaticamente.

### Exportação

**Exportar .sprite** gera uma nova subpasta com um PNG RGBA por quadro,
`animation.sprite` e, opcionalmente, uma ação espelhada `-left`.
O editor alerta se partes podem ultrapassar o canvas (estimativa conservadora)
e rejeita quadros completamente vazios. A subpasta deve ser nova; o
`puff.sprite` principal não é modificado. Abra o resultado na janela
tradicional para inspecioná-lo e, depois de aprovar, incorpore os quadros
à ação correspondente. A incorporação automática ao personagem e a validação visual de suas
animações reconstruídas são próximas etapas.

Teste do núcleo: hierarquia, posição/rotação, pivôs e reparenting,
opacidade, interpolação, loops, recortes, projeto JSON e reabertura de
arquivos exportados com SpriteDocument. Os testes não substituem a
validação da interface gráfica no Windows nem a qualidade da animação
no jogo.

## Puff Master Model — ações fundamentais

Na janela Rig 2D, clique **Abrir rig** e selecione
`tools/sprite-studio/models/puff-small.rig.json`.

O projeto tem 10 camadas: tronco, cabeça/crista/bico, duas asas, duas pernas,
dois pés, pálpebra e uma expressão exclusiva de Game Over. As fontes de arte própria são `small/stand-0.png`,
`small/walk-0.png`, `small/fall-0.png` e o recorte de idle em
`atlas/special.png`. O construtor recorta regiões
manualmente definidas, reconstitui pequenas partes ocultas com amostras da
paleta original e articula a montagem. Nenhuma imagem externa é usada.
A ordem de camadas permite que os pés e as asas próximas cruzem o corpo;
o membro distante permanece atrás do tronco.

Ações disponíveis:
- `small-stand-right`: 40 quadros a 10 FPS, respiração suave e piscadas.
- `small-idle-right`: 40 quadros a 12 FPS, retorno 5, cochilo e breve
  despertar com as asas.
- `small-walk-right`: 9 quadros (1 entrada e 8 de ciclo), 14 FPS,
  retorno 2. Os quadros da caminhada aprovada foram mantidos integralmente.
- `small-run-right`: 9 quadros (1 entrada e 8 de ciclo), 15 FPS,
  retorno 2. Inclinação à frente, contatos alternados e fases de voo.
- `gameover`: 4 quadros a 30 FPS em repetição, batimento das asas
  e chutes alternados. A expressão exclusiva usa pupila contraída,
  sobrancelha elevada e o bico ligeiramente aberto para transmitir susto.
  O rig não simula a queda física; isso é função do jogo.

A pálpebra é uma camada de sobreposição usada nas ações de stand/idle.
A camada expressao-gameover só aparece em Game Over, preservando as
outras 98 imagens renderizadas.
Em modo Montagem os componentes se sobrepõem sem aplicar os keyframes;
para visualizar olhos abertos e piscadas, use o modo **Animar**.
O projeto ainda usa a hitbox comum de 32 × 32 de Small Puff; a âncora
específica de Game Over será avaliada quando incorporarmos a ação ao jogo.

Essas ações são estudos editáveis, não foram incorporadas ao `puff.sprite`
do jogo. A pose de pé não é uma cópia pixel a pixel do PNG de origem:
os pés foram separados e recompostos para permitir seu movimento. A
articulação da cabeça tem uma sobreposição de pescoço; rotações amplas
podem exigir retoque. Não há deformação de malha ou rig facial nesta fase.

O construtor é reproduzível a partir da arte que já existe:

```powershell
.\.venv\Scripts\python.exe .\build_puff_master.py --output .\models\puff-small-rebuilt.rig.json
```

O comando recusa sobrescrever um projeto já existente. Use `--output`
para uma saída diferente; use `--force` somente se realmente quiser
recriar o arquivo mestre e descartar alterações nele.

## Coleção completa de Puff — revisão antes da integração

No PowerShell, a partir de `C:\Dev\SupertuxON\tools\sprite-studio`:

```powershell
.\.venv\Scripts\python.exe .\build_puff_collection.py
```

O construtor cria **puff-review/puff.sprite** e cinco projetos Rig 2D em
`puff-review/rigs/`: small, big, small-wide, big-wide e big-compact.
Abra o primeiro no editor de sprites tradicional (todas as ações no
mesmo documento); abra os projetos JSON no editor Rig 2D para modificar
as articulações. O master original (as cinco ações aprovadas) continua
inalterado. As animações de crescimento são renderizadas pelo construtor,
e não por um único rig de tamanho fixo.

- 42 ações-base reconstruídas, incluindo as cinco aprovadas.
- Quatro ações preservadas: escalada Small/Big, crescimento durante
  escalada e forma estática de pedra. Todas as 266 ações e seus nomes,
  dependências, hitboxes e dimensões originais permanecem presentes.
- Big Puff tem corpo alongado e animações retargetadas; para agachar,
  rastejar e girar, utiliza-se uma postura compacta distinta.
- Os quadros aprovados de Game Over mantêm sua expressão e são
  reposicionados no canvas 96x64 com âncora original (32,16,32,32).

O pacote é uma candidata de revisão visual e não modifica
`data/images/creatures/puff/` nem exige nova compilação do editor. Para
regerar sem sobrescrever alterações, indique outra pasta com
`--output .\puff-review-v2`. O validador estático antigo do jogo exige
as quantidades antigas de walk/run; quando integrarmos esta candidata,
será atualizado para o novo contrato de animação. A validação aqui
confere o contrato de nomes, espelhamento, hitboxes, quadros visíveis,
limites do canvas e integridade do master. Não substitui a inspeção
visual no Sprite Studio ou o teste no jogo.

### Revisão das bordas das asas

O modelo mestre recebeu uma limpeza pontual nas duas camadas de asa:
pixels claros que pertenciam ao peito/pescoço foram removidos, e pixels
marrons da borda foram neutralizados com a paleta original das penas.
Os pivôs, camadas restantes e keyframes do master não foram alterados.
A limpeza também é aplicada após redimensionar a asa no Big Puff e nas
transformações intermediárias. Para revisar sem perder a coleção
anterior:

```powershell
.\.venv\Scripts\python.exe .\build_puff_collection.py --output .\puff-review-wing-fix
```

Abra `puff-review-wing-fix/puff.sprite` no Sprite Studio.

### Ajustar manualmente o recorte (mesma camada em todas as animações)

Abra `models/puff-small.rig.json` em **Rig 2D**. Escolha uma ação e
quadro para visualizar o problema, selecione a camada `asa-proxima` (ou
outra peça que realmente contenha o pixel indevido) e clique **Editar
pixels**.

- Botão esquerdo: apaga o pixel; arraste para apagar vários.
- Botão direito: restaura pixels da imagem que foi aberta no diálogo.
- Desfazer/Refazer e Restaurar tudo operam somente na edição atual.
- A prévia mostra o efeito da edição no quadro escolhido.
- **Aplicar a todas as ações** troca somente a imagem da camada no
  rig aberto, preservando dimensões, pivô, hierarquia e keyframes.
  O botão **Cancelar** descarta todas as alterações do diálogo.

Salve com **Salvar como** em `models/puff-small-manual.rig.json`,
mantendo o master fornecido intacto. Gere uma nova coleção com o seu
master corrigido (o script não sobrescreve uma pasta existente):

```powershell
.\.venv\Scripts\python.exe .\build_puff_collection.py --master .\models\puff-small-manual.rig.json --output .\puff-review-manual
```

Abra `puff-review-manual/puff.sprite` no editor tradicional. Todos os
movimentos derivados do master recebem a edição, incluindo as variantes
Big, aquáticas, horizontais e seus espelhamentos; as quatro ações com
arte própria preservada não são alteradas. O construtor mantém a lógica
de posicionamento automático dos movimentos horizontais. Se o defeito
aparecer na prévia mesmo com a asa limpa, confira também tronco/cabeça:
o editor não presume em qual camada estava o pixel claro.

### Corrigir a linha horizontal do tronco sem perder edições manuais

A faixa escura de 13 pixels na região onde a asa original cobria o
tronco foi corrigida no master distribuído. Se você já editou as asas em
um arquivo próprio, use esse arquivo como entrada (não recrie o master
a partir dos PNGs):

```powershell
.\.venv\Scripts\python.exe .\repair_puff_torso.py --master .\models\puff-small-manual.rig.json --output .\models\puff-small-manual-torso.rig.json
.\.venv\Scripts\python.exe .\build_puff_collection.py --master .\models\puff-small-manual-torso.rig.json --output .\puff-review-torso-fix
```

O reparo altera apenas os pixels do preenchimento antigo que ainda
correspondem à cor esperada. Ele conserva o canal alfa, dimensões,
pivôs, keyframes e demais camadas do seu rig. A entrada e a coleção
anterior não são modificadas. Abra o novo `puff.sprite` para revisão.

### Reduzir a faixa clara na emenda cabeça/tronco

A inspeção dos quadros mostrou que a interpolação bicúbica do contorno
inferior da cabeça gerava valores de cor mais claros do que a paleta
vizinha em rotações/posições fracionárias. A renderização agora usa
interpolação bilinear restrita à região do pescoço, com transição suave
para o restante da cabeça. O mesmo tratamento é aplicado ao
redimensionamento Big Puff e às transformações de crescimento.
Não é necessário modificar o arquivo rig personalizado.

Para regenerar a coleção sem sobrescrever a anterior:

```powershell
.\.venv\Scripts\python.exe .\build_puff_collection.py --master .\models\puff-small-manual-torso.rig.json --output .\puff-review-neck-fix
```

Abra `puff-review-neck-fix/puff.sprite` no editor. Para visualizar
a correção diretamente no Rig 2D do executável, recompile o Sprite Studio
com `build_windows.ps1`; o arquivo mestre continua o mesmo.

## Rig 2D completo — todos os movimentos em um arquivo

A geração agora escreve também `rigs/puff-complete.rig.json` (formato
de coleção v2) ao lado dos projetos individuais. É autocontido e
carrega as 266 ações do jogo: 46 fontes (39 articuladas e sete como
pilhas de quadros), 44 espelhamentos e 176 aliases. A coleção preserva
os diferentes canvases e hitboxes, incluindo Game Over. Cada ação
espelhada ou clonada aponta para sua fonte, não para outra cópia das
peças. O menu Ação do Rig 2D permite navegar por todas elas.

Para usar com seu master personalizado, atualize/recompile o Sprite
Studio e gere a coleção em uma pasta nova:

```powershell
.\.venv\Scripts\python.exe .\build_puff_collection.py --master .\models\puff-small-manual-torso.rig.json --output .\puff-review-complete
```

Abra `puff-review-complete/rigs/puff-complete.rig.json` em **Abrir rig**.
As ações articuladas permitem editar peças e poses; as sete feitas
com quadros inteiros (climb Small/Big, quatro crescimentos e earth-stone)
permitem editar/posicionar os quadros como camadas, mas ainda não têm
ossos separados. Para arrastar articulações de uma ação espelhada,
selecione sua ação-fonte indicada na barra de status.

Edite e use **Salvar como** para manter uma cópia da coleção. Para
renderizar a coleção editada inteira, sem descartar os ajustes feitos
nos grupos:

```powershell
.\.venv\Scripts\python.exe .\build_puff_collection.py --collection .\puff-review-complete\rigs\puff-complete.rig.json --output .\puff-review-edited
```

Abra `puff-review-edited/puff.sprite` no editor de sprites. A saída
de revisão exige as dimensões e hitboxes originais do jogo. Não
sobrescreve os assets ativos. As alterações numa camada da coleção
afetam o grupo correspondente e seus aliases; para mudanças anatômicas
globais em todos os tamanhos/posições, continue usando o master global
original e gere uma nova coleção antes de fazer refinamentos específicos.
O formato v1 continua aceito pelo editor.

## Testar as sprites diretamente no jogo sem substituir os assets originais

Feche o SuperTuxON e salve o .sprite aberto no editor. Use o caminho
exato do arquivo de revisão que deseja testar:

```powershell
.\.venv\Scripts\python.exe .\launch_puff_preview.py --sprite .\puff-review-complete\puff.sprite
```

Se você exportou novas modificações da coleção, indique
`puff-review-edited/puff.sprite` ou o outro arquivo realmente aberto.
O lançador confere as 266 ações, as imagens, os quadros e a geometria
original da revisão. Copia somente o manifesto e as imagens
referenciadas para `build/puff-test-user/images/creatures/puff/` e
executa `build/Debug/supertux2.exe --userdir <pasta de teste>`.
O código do jogo monta a pasta de usuário antes dos dados normais
(PhysFS), portanto as sprites de revisão têm prioridade sem copiar
todo o jogo. Não é necessária uma nova compilação.

A pasta de teste possui perfil/configurações próprios, inicialmente
novos. Configure os controles/coop nela se necessário; testes
posteriores reaproveitam sua configuração. Feche o jogo antes de
trocar as sprites; o lançador mantém a versão anterior da sobreposição
em uma pasta `build/puff-preview-backup-*`. Para voltar ao jogo
normal, execute o mesmo .exe sem `--userdir`. Para apenas preparar a
sobreposição, acrescente `--prepare-only`; para executar outro binário,
use `--exe`. Não use como pasta de teste seu perfil normal.

O lançamento foi verificado contra o código de montagem do jogo; o
teste automatizado valida os arquivos e a sobreposição, não a execução
gráfica no Windows.

## Exportar todas as sprites de Puff em um PNG transparente

```powershell
.\.venv\Scripts\python.exe .\export_puff_sheet.py --sprite .\puff-review-complete\puff.sprite --output .\Puff_Spritesheet_Completa.png
```

Use o .sprite que você realmente editou ou exportou, preservando todos
os seus ajustes locais. O exportador reúne as ações diretas e espelhadas
em uma grade transparente, sem redimensionar os quadros, e utiliza
uma célula vazia como separador entre ações. Os clones não geram
cópias redundantes, pois reutilizam os mesmos quadros. O PNG contém
um índice de regiões por ação em seus metadados de texto. Use
`--columns` para modificar o número de colunas; o arquivo de saída deve
ser novo para evitar sobrescritas.

## Corrigir a emenda clara do pescoço do Big Puff

O tronco alongado do Big Puff revelava pixels creme herdados da
bochecha do Small Puff. A geração agora retoca apenas a faixa interna
superior do tronco, preservando a transparência, o peito, as juntas,
as poses e as hitboxes. A correção é aplicada ao Big, Big-wide e aos
crescimentos articulados renderizados pelo gerador.

Para gerar uma coleção nova com o master personalizado:

```powershell
.\.venv\Scripts\python.exe .\build_puff_collection.py --master .\models\puff-small-manual-torso.rig.json --output .\puff-review-big-neck-fix
```

Se já houver edições específicas na coleção completa, prefira:

```powershell
.\.venv\Scripts\python.exe .\build_puff_collection.py --collection .\puff-review-complete\rigs\puff-complete.rig.json --repair-big-neck --output .\puff-review-big-neck-fix
```

A segunda opção corrige apenas os troncos compartilhados Big/Big-wide;
preserva inclusive as pilhas de quadros de crescimento já renderizadas.
Use a primeira opção para regenerar também essas transições, caso não
precise manter alterações específicas da coleção. Escolha o caminho
do JSON realmente editado e uma pasta de saída que ainda não exista.
Nenhuma das duas opções exige recompilar o jogo ou o editor.

## Puff atual — coleção modular em PNG (fluxo recomendado)

Feche o jogo e salve alterações pendentes do editor. Consolide a coleção
mais recente que realmente aprovou (não o master de referência):

```powershell
.\.venv\Scripts\python.exe .\puff_parts.py --collection .\puff-review-big-neck-fix\rigs\puff-complete.rig.json --clean-old
```

O comando cria `puff-current/` e verifica cada quadro das 266 ações
antes de remover as pastas de revisão anteriores `puff-review*` que
tenham manifesto e pasta de rigs. **Essas pastas são excluídas**, não
arquivadas; salve ajustes específicos que deseje preservar na coleção
de entrada antes de prosseguir. Ajustes feitos somente no .sprite
não são importados automaticamente. Não apaga os mestres em `models/`,
os dados ativos do jogo nem outros projetos. A nova pasta contém:

- `parts/`: PNGs RGBA individuais; peças idênticas de diferentes
  grupos compartilham o mesmo arquivo. Big e Small têm peças próprias
  quando suas dimensões ou desenhos diferem.
- `frames/`: quadros completos das sete ações especiais ainda não
  articuladas (escalada, crescimentos, earth-stone).
- `puff-parts.rig.json`: manifesto v3 que referencia os PNGs e mantém
  hierarquia, pivôs, posições, keyframes, FPS, loops e aliases.
- `puff.sprite` e `review-atlas/`: saída renderizada pronta para teste.

Recompile o Sprite Studio uma vez para abrir o manifesto v3 diretamente.
Para editar externamente, mantenha as dimensões e a transparência de cada
PNG, reabra o manifesto no Rig 2D e regenere a saída:

```powershell
.\.venv\Scripts\python.exe .\puff_parts.py --collection .\puff-current\puff-parts.rig.json --replace-current
```

Para editar poses no Rig 2D, abra o manifesto e grave o projeto editado
em um JSON novo (fora de `puff-current`). O editor salva um snapshot
autocontido v2; use-o no comando anterior no lugar do manifesto para
reexportar os PNGs/poses, substituindo somente o pacote atual após revisão
automática. A montagem continua sendo feita localmente, sem geração
de imagens. A cabeça inclui crista, bico e olho; pálpebra e expressão
de Game Over permanecem independentes.

Para testar e remover backups de overlays de testes antigos:

```powershell
.\.venv\Scripts\python.exe .\launch_puff_preview.py --sprite .\puff-current\puff.sprite --prune-backups
```

A coleção mantém os sete grupos de quadros especiais, sem afirmar que
foram convertidos em anatomia articulada. A criação de um rig traseiro
e a conversão dos crescimentos para peças são trabalhos distintos.

## Big Puff — fechar a abertura entre cabeça e tronco

Com a coleção modular atual, feche o jogo e o Sprite Studio, salve
suas alterações de rig e execute:

```powershell
.\.venv\Scripts\python.exe .\puff_parts.py --collection .\puff-current\puff-parts.rig.json --repair-neck-join --replace-current
```

O reparo aproxima o encaixe do queixo ao peito no referencial do
tronco, usando a posição do último pixel creme opaco da cabeça.
Adiciona apenas o deslocamento necessário à montagem e a cada
animação, mantendo ângulos e variações originais de movimento.
Funciona nos grupos Big e Big-wide, incluindo inclinações de natação
e deslizamento. Os PNGs, a hitbox, o Small Puff e os quadros
especiais pré-renderizados não são editados. A opção é idempotente,
e valida as dimensões das peças antes de fazer o ajuste. O gerador
de coleções novas também aplica o ajuste. Não requer recompilar
o editor ou o jogo.
