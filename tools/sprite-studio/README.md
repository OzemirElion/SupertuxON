# SupertuxON Sprite Studio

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
