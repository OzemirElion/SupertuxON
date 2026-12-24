# SupertuxON — Personagens jogáveis e seleção

**Revisão:** 0.4 — caminhada e escalada revisadas após teste no Windows  
**Status:** novo foco do projeto. O desenvolvedor compilou e executou o jogo no Windows e relatou que o multiplayer local já satisfaz suas expectativas. Preservar o comportamento multiplayer existente. Não há, nesta etapa, requisito de modificar câmera, limite de jogadores, controles, colisões, progressão ou regras de respawn.

## 1. Objetivo

Permitir que cada jogador escolha seu personagem independentemente, incluindo o Tux original e novos personagens criados com arte própria. O jogador continua sendo a classe `Player`; a identidade do personagem é uma entidade de dados distinta. A primeira implementação deve preservar física e habilidades existentes até que o design de personagens determine explicitamente outra estratégia.

## 2. Evidências do código

- `src/object/player.cpp:160–165`: o construtor instancia `MovingSprite` com o caminho fixo `images/creatures/tux/tux.sprite`; usa o ID para obter seu controlador.
- `src/object/player.cpp:130–134`: dimensões físicas do Tux são constantes; não confundir tamanho da imagem com hitbox. `Player::draw()` seleciona os nomes de ações conforme estado, bônus e direção e aplica cor por power-up. Parte das ações é usada também para determinar a conclusão da animação.
- `src/object/moving_sprite.cpp:187–194`: `change_sprite` troca o sprite e atualiza a hitbox, o que exige cautela durante uma partida.
- `src/sprite/sprite_data.cpp` / `sprite_manager.cpp`: carregamento de definições `.sprite`, imagens, regiões e ações espelhadas.
- `data/images/creatures/tux/tux.sprite`: 266 nomes de ações distintos; 287 caminhos PNG distintos (140 de small, 138 de big, 1 de earth e 8 de cutscene). Contagem de referências textuais, não de quantidade de arquivos existentes nem de todos os recursos do jogo. A definição reúne seis estados principais: small, big, fire, ice, air e earth, com transições e ações especiais.
- `src/supertux/menu/multiplayer_player_menu.cpp`: menu existente por ID de jogador, lugar possível para incluir edição de personagem.
- `src/supertux/gameconfig.cpp/.hpp`: configurações persistentes; avaliar armazenamento por slot do jogador, com default/fallback para Tux e compatibilidade com configurações antigas.
- `src/supertux/level.cpp` e `game_session.cpp`: pontos de criação normal e entrada de novo jogador em sessão.
- `src/supertux/player_status.cpp/.hpp`: bônus e bolsas individuais; não utilizar identidade visual como substituto de `BonusType`.
- `src/worldmap/tux.cpp`: avatar do mapa tem sprite independente, escolhido pelo save e por objetos SpriteChange. Não modificar esse sistema automaticamente.
- Scripts legados podem referenciar `Tux`, `Tux2` e IDs atuais. Não renomear objetos de script com o nome do personagem selecionado.

## 3. Arquitetura proposta

```mermaid
flowchart TD
  Menu[Seleção de personagem] --> Pref[Preferência por slot/ID]
  Catalog[Catálogo de personagens] --> Pref
  Pref --> Player[Player]
  Catalog --> Player
  Player --> Sprite[Sprite e animações]
  Controller[Controller independente] --> Player
  Player --> Physics[Física e colisão atuais]
  Player --> Status[Power-ups e estado atual]
```

Definição conceitual de personagem: ID estável independente de tradução e nome de objeto; nome de exibição; caminho de definição de sprite; imagem de seleção; metadados opcionais (proposta). Preferir catálogo centralizado e validação, sem hardcodes espalhados. Começar com Tux como default e adicionar novo personagem original apenas após a arte demonstrar cobertura das ações necessárias.

Não confundir `player_id` (slot/controlador), UID (objeto) e `character_id` (identidade selecionada). Personagens podem ser escolhidos independentemente. A política sobre duplicidade da escolha, persistência por perfil, alteração durante gameplay, habilidades distintas e localização da interface está pendente de design.

## 4. Contrato de animação e arte

- As definições devem seguir o formato `supertux-sprite` já suportado pelo motor e incluir nomes exigidos pela máquina de estados existente.
- Ações de andar, correr, pular, cair, nadar, escalar, deslizar, pegar objetos, agachar, rastejar, girar, morrer, idle, transformação e estados de power-up precisam de cobertura funcional.
- O Tux original contém espelhamento e reutilização de frames. Não é obrigatório criar 266 animações do zero; uma ação válida pode reutilizar uma sequência compatível quando isso respeita a semântica do estado e sua duração. Ações que controlam transições devem terminar corretamente.
- Manter âncora e dimensões físicas compatíveis enquanto a física for compartilhada. Verificar que tamanho visual e hitbox não divergem de forma prejudicial.
- Arte e silhueta de novos personagens originais; manter compatibilidade estética com o universo sem copiar personagens de outros jogos. Nenhum recurso externo sem autorização/licença.
- Verificar cores de power-up, pedra, efeitos de dano, transparência, espelhamento e sobreposição de número de jogador.

## 5. Sequência sugerida

1. Definir conceito e visual do primeiro personagem, política de habilidades e UX da seleção.
2. Implementar registro de personagens e seleção por jogador; Tux como fallback. Preservar saves antigos e APIs de script.
3. Criar primeiro pacote original com conjunto mínimo de ações para teste. Validar a cobertura completa antes de expor como personagem final.
4. Integrar seleção nos menus escolhidos, incluindo solo e multiplayer. Resolver quando aplicar a mudança: preferencialmente na próxima criação de Player em fase; mudança em fase exige preservar ação, posição, direção, hitbox e estado.
5. Testar os estados de ambos os personagens, reprodução de animações, entrada/saída, morte e renascimento, mudanças de setor, scripts, power-ups, checkpoint e save.
6. Repetir o processo para os próximos personagens sem duplicar código da entidade Player.

## 6. Critérios de aceite iniciais

- Tux continua funcionando com aparência, animações e física originais após introduzir o catálogo.
- P1 e P2 podem ter personagens distintos sem alterar o controle de cada um.
- O personagem escolhido mantém sua identidade quando recolhe itens, morre e renasce, muda de setor e inicia outra fase.
- O jogo não trava nem usa sprite inválido ao carregar configuração antiga, ID inexistente ou recursos ausentes. Fallback claro para Tux.
- Ações necessárias ao gameplay têm cobertura validada; nenhuma transição depende de animação ausente.
- O comportamento multiplayer original permanece intacto e não são introduzidos novos limites de participação.

## 7. Decisões em aberto

- Personagens: nomes, espécies, conceito visual, proporção e paleta.
- Física: idêntica ao Tux ou diferenças intencionais por personagem.
- UX: selecionar antes da partida, no menu individual multiplayer ou em ambos.
- Duplicidade: permitir dois jogadores selecionando o mesmo personagem?
- Persistência: por slot da configuração, por perfil/save ou apenas por sessão.
- Escopo de mapa-múndi, sons e cutscenes: manter originais no protótipo ou produzir recursos próprios.

## 8. Primeira implementação — catálogo e preferências

O conceito original de Puff (papagaio-do-mar) foi aprovado pelo desenvolvedor: plumagem azul-marinho e marfim, bico laranja/amarelo, pés alaranjados e topete, com formas compacta e alta. Frost, Snow e Flake permanecem candidatos futuros.

- `src/supertux/character_catalog.hpp/.cpp`: catálogo centralizado de IDs estáveis, nomes, caminhos de sprite e estado de liberação. Tux é o padrão; Puff está registrado, porém deliberadamente bloqueado (`release_ready = false`).
- `Config::player_characters`: preferências persistidas no bloco `player_characters` do arquivo de configuração; `slot` é zero-based. Configurações antigas e IDs desconhecidos resolvem para Tux. Slots não têm limite novo. Um ID conhecido mas ainda bloqueado pode ser armazenado no arquivo sem ativar seu sprite.
- `Player`: resolve a definição na construção; guarda o ID visual independentemente de controles e nomes de script. A preferência vale para novas instâncias (nova fase/reinício ou novo jogador), não para respawn que reutiliza a mesma instância.
- Menu Multiplayer > Manage Players > Player N: mostra o personagem escolhido para a próxima fase. Quando existir outro personagem disponível, o item será interativo e percorrerá as opções, salvando a preferência. Enquanto só houver Tux, é uma linha informativa. Tradução inicial pt_BR incluída.
- A preferência pertence ao slot numérico, não ao dispositivo. Se o motor renumerar um jogador que já existe, sua aparência não muda durante aquela instância; numa nova instância vale a preferência do slot atual. Dois jogadores poderão escolher o mesmo personagem. Mapa-múndi, sons, cutscenes, controles, física, limites e regras de multiplayer permanecem como antes.
- Para liberar novos personagens, o registro exibe apenas recursos marcados como prontos e cujo sprite carregue com sucesso e tenha todas as ações do sprite de referência com frames. Essa checagem é uma defesa inicial, não certifica as imagens, os tempos de transição, a qualidade visual, o alinhamento ou hitboxes; os testes de integração do pacote continuam indispensáveis.

### Validação

`CharacterCatalogTest` está integrado aos testes CMake e não depende de SDL. Abrange defaults, ID inválido, preservação de preferências independentes, duplicidade, slots adicionais e o bloqueio de liberação do Puff. O teste pode ser compilado isoladamente com C++17.

Passos para validação do build Windows:
1. Compilar o alvo `supertux2` em Debug usando a configuração vcpkg existente.
2. Em Multiplayer > Manage Players, abrir P1 e P2 e verificar a linha Personagem; deve indicar Tux e não oferecer opção quebrada.
3. Jogar solo e em cooperação, testar power-ups, morte, reinício, troca de fase e adicionar/remover o segundo jogador. O comportamento deve ser idêntico ao anterior.
4. Salvar/reabrir configurações antigas e conferir que o personagem padrão não mudou.

A implementação ainda não inclui arte utilizável do Puff. A fase seguinte será produzir e validar o pacote de sprites e então liberar seu ID no catálogo.


## 9. Protótipo artístico 01 — repouso e caminhada

O desenvolvedor confirmou no Windows que a implementação do catálogo compilou e funcionou após reconfigurar o CMake. O conjunto artístico inicial em `data/images/creatures/puff/` contém dez PNGs RGBA originais: cinco por tamanho (uma pose de repouso e quatro quadros de caminhada), com oito ações incluindo espelhamento. Os quadros foram redimensionados à mesma escala, alinhados à linha de chão e verificados quanto a dimensões e transparência. A passada e os timings ainda são provisórios. Não foi feito teste do Puff em execução, pois o manifesto permanece incompleto e o catálogo mantém o personagem bloqueado. Próximo lote: salto, queda e corrida, seguido pelos demais estados e transformações.


## 10. Protótipo artístico 02 — corrida, salto e queda

Adicionados doze PNGs originais RGBA, totalizando 22 PNGs em `data/images/creatures/puff/`. O manifesto passa a conter 20 nomes de ações compatíveis com o contrato do motor (repouso, caminhada, corrida, salto e queda em Small e Big, nas duas direções). Corrida usa quatro quadros por forma a 15 FPS; salto e queda usam, por enquanto, pose única com uma repetição. As dimensões dos canvases permanecem 64×64 e 64×88; a segunda folha foi escalada a 18% para preservar as proporções do primeiro lote. Corrida mantém linhas de chão; as poses aéreas são alinhadas pelo corpo. Verificados localmente PNGs RGBA, limites alfa, nomes das ações e referências de arquivos/espelhamento. O Puff ainda não foi testado em jogo nem liberado no catálogo. A próxima etapa inclui ações terrestres avançadas e transições de salto/queda.


## 11. Protótipo artístico 03 — cobertura integral e liberação experimental

O pacote agora cobre **266 de 266 nomes de ação** do contrato atual: 46 ações com quadros próprios, 44 espelhadas e 176 clones para as variantes de bônus. São 22 PNGs individuais e seis atlas RGBA (28 arquivos PNG no total), contendo 72 regiões de quadros usadas, incluindo 48 novas poses e dois quadros de alinhamento de crescimento. Os atlas são carregados pelo formato nativo `regions` de SuperTux. Nenhuma arte do Tux foi modificada ou reutilizada como quadro do Puff.

- Repouso, idle, scratch, caminhada, corrida, salto, queda, walljump, skid, kick, escalada, deslizar, slidejump, float, swim, boost, swimjump, agachar, rastejar, backflip, buttjump, stomp, gameover e credits possuem ações coerentes para os estados onde são exigidos.
- Grow, swimgrow, climbgrow e slidegrow são sequências finitas (`loops 1`) com poses pequena, intermediária e grande, para que a máquina de estados possa concluir a transformação.
- Fire, ice, air e earth reutilizam o conjunto Big Puff através de `clone-action`, mantendo a paleta de bônus aplicada pelo motor. O modo pedra tem uma pose de estátua original. Costumes inéditos para cada bônus ainda não foram criados.
- Ações espelhadas têm FPS explicitamente iguais à ação direita. Ações horizontais usam canvas 96×64 com referência de colisão 32×32 centralizada; as verticais preservam os canvases 64×64/64×88. A física do motor não foi modificada.
- `docs/supertuxon/validate_puff_assets.py` valida o contrato estático, estrutura dos manifests, existência e cabeçalho RGBA dos arquivos, dimensões das regiões, referências de clones/espelhamentos, consistência dos canvases, âncoras e transições finitas. A verificação local produziu PASS (266/266 ações). Extrações dos atlas também foram comparadas pixel a pixel com seus quadros intermediários. `CharacterCatalogTest` foi atualizado e aprovado com C++17 isolado.
- O catálogo libera Puff na branch de desenvolvimento para o primeiro teste jogável. A validação dinâmica existente de carregamento e cobertura de ações permanece ativa e fará fallback para Tux se o sprite não for aceito pelo motor.

**Limitações:** trata-se de um protótipo funcional de animação, não arte final. Várias ações possuem uma única pose ou poucos quadros; caminhada, corrida, natação e backflip precisam de avaliação em execução e refinamento de cadência. Não foi executado o jogo completo neste ambiente. A validação de C++ isolada e de recursos não substitui compilação do jogo, testes de renderização/colisões, power-ups, respawn e troca de fases no Windows. Não liberar como versão estável até completar esses testes.

### Checklist de integração Windows

1. Atualizar `feature/local-coop`, conferir o status do Git, reconfigurar o CMake sem apagar a pasta build e recompilar Debug.
2. No menu Multiplayer > Gerenciar jogadores > Jogador N, alternar Personagem para Puff; iniciar/reiniciar uma fase para aplicar. Testar P1 Tux/P2 Puff e P1 Puff/P2 Tux.
3. Conferir proporções em pé e em movimento, alinhamento ao chão, direção, salto, queda e dano/morte/respawn. Testar em especial crescer, nadar/crescer na água, escalar/crescer em escadas, slidegrow, backflip, buttjump e transformação de pedra. Testar todas as flores/bonus, mudança de setor e avanço de fase.
4. Voltar ao menu após sair da partida e confirmar persistência da escolha. Se Puff não aparecer, conferir branch, arquivos de dados e logs de carregamento antes de alterar código.


## 12. Revisão de arte 04 — caminhada e corda (feedback do teste)

Problemas relatados pelo desenvolvedor: na caminhada (não corrida), os pés não completavam o ciclo alternado; ao subir na corda, a pose parecia estática e semelhante a um salto.

- `walk-small-v2.png` e `walk-big-v2.png`: oito quadros distintos por forma, alternando pé próximo e distante (com sombreamento identificável), ciclo de 16 FPS. Caminhada esquerda espelhada com o mesmo FPS; corrida intocada.
- `climb-v2.png`: quatro quadros por forma a 10 FPS. Duas poses originais de costas para o jogador, agarrando o eixo da corda, e seus espelhamentos, alternando nitidamente asas e pés. A transição `climbgrow` utiliza a mesma postura, incluindo forma intermediária; sequência continua finita.
- O motor existente pausa a animação quando a velocidade física na escalada é zero e retoma quando há movimento fora da transformação. A arte anterior era pouco diferenciada. Não foi alterada a física nem o C++ neste lote; caso o Puff continue realmente congelado ao subir, comparar com o Tux na mesma corda e investigar o estado de pausa em execução.
- A validação estática passou com 266/266 ações, 23 PNGs referenciados e 83 regiões de quadro distintas. Confirmados oito quadros diferentes por caminhada e quatro por escalada em cada forma, além da correspondência pixel a pixel das 26 novas regiões com os respectivos quadros. O validador exige esses ciclos e repetição infinita das variantes. A fluidez e o vínculo visual com a corda continuam em validação de gameplay.
