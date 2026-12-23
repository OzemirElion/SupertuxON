# SupertuxON — Especificação funcional do Local Co-op

**Revisão:** 0.1 — 23/12/2026  
**Status:** referência histórica; escopo de alterações multiplayer suspenso após o teste do desenvolvedor. O foco atual é [personagens selecionáveis](CHARACTERS_SPECIFICATION.md). Preservar o multiplayer existente; os requisitos e propostas abaixo não são compromissos da etapa atual.  
**Base:** SuperTux 0.7.0, commit `01113f60a5935d922714a4b76c1dae11f1608873`.  
**Branch:** `feature/local-coop`.  
**Documento técnico associado:** [ARCHITECTURE.md](ARCHITECTURE.md).

## 1. Objetivo

Oferecer uma experiência cooperativa local na mesma tela para até dois jogadores, aproveitando o suporte existente do SuperTux. O jogador 2 usa inicialmente uma instância de Tux com identificação própria. O jogo permanece plenamente utilizável em modo solo. A referência de gênero é plataforma cooperativa em tela compartilhada, sem copiar personagens, arte, fases, menus ou identidade de outros jogos.

## 2. Escopo e decisões

| Tema | Decisão inicial |
|---|---|
| Participação | 1 ou 2 jogadores simultâneos (requisito). |
| Tela | Uma câmera compartilhada, sem split-screen (requisito). |
| Personagens | Tux para os dois; distinguir P1 e P2 (proposta visual a aprovar). |
| Dispositivos | Teclado + gamepad, dois gamepads, e teclado compartilhado se mapeamentos independentes e hardware permitirem. |
| Campanha | Utilizar fases originais; priorizar níveis comuns e preservar saves. |
| Moedas, tuxdolls, checkpoints | Manter política compartilhada existente até aprovação de mudança. |
| Bônus / item pocket | Independentes por jogador, conforme estado atual do código. |
| Morte individual | Preservar retorno nativo próximo ao companheiro inicialmente; melhorar segurança e clareza. |
| Derrota coletiva | Manter regras de reinício/último checkpoint do SuperTux. |
| Limite interno | Não remover suporte genérico a mais jogadores; impedir terceiro participante no modo 1.0, inclusive quando um dispositivo extra conecta. |
| Coop avançado | Resgate, impulso, transporte e outras interações são propostas posteriores, não exigências da primeira build. |

Não estão no escopo inicial: rede/online, quatro jogadores expostos na interface, novas fases obrigatórias, personagens adicionais, split-screen, reescrita da engine, modificação da campanha em massa.

## 3. Requisitos funcionais

| ID | Requisito | Critério de aceite |
|---|---|---|
| F01 | Seleção solo/co-op | Iniciar 1 ou 2 jogadores por fluxo claro; sem terceiro jogador ativo no modo co-op inicial. |
| F02 | Associação independente | Cada ação de P1 e P2 controla exclusivamente sua entidade, salvo ações de UI deliberadamente compartilhadas. |
| F03 | Identificação | Distinguir jogadores durante movimentação, inclusive quando ambos usam o mesmo bonus. Mostrar indicador estável e legível; aparência final a decidir. |
| F04 | Spawn | Ambos surgem em posições válidas e próximas; sem sobreposição problemática, dentro de sólido ou morte imediata. |
| F05 | Câmera | Ambos os jogadores ativos permanecem visíveis em gameplay normal dentro de faixa confortável; sem oscilação abrupta ou exposição indevida fora dos limites da fase. |
| F06 | Separação | Definir política de distância máxima para manter legibilidade. Uma vez aprovada, não permitir que jogador fique preso após recuperar distância. |
| F07 | Estado individual | Dano, bônus e item pocket de P1 não alteram o correspondente de P2 inadvertidamente. |
| F08 | Estado compartilhado | Moedas, checkpoint, tempo e objetivo da fase têm resultado coerente, sem duplicar coleta/contagem. |
| F09 | Retorno | Se P1 ou P2 morrer enquanto outro continua, o morto pode retornar em local válido pelo fluxo nativo; sem reiniciar a fase por morte individual. |
| F10 | Derrota | Quando ambos são eliminados, executar um único processo de reinício/checkpoint; sem softlock. |
| F11 | Transição | Portas/troca de setor não deixam companheiro ausente, preso ou com controle incorreto. Ambientes com regras especiais devem ser testados. |
| F12 | Conclusão | Concluir uma fase cooperativa e registrar progresso uma única vez, sem bloquear a sequência por jogador ausente/morto. Regra final para chegada de P1/P2 requer aprovação. |
| F13 | Dispositivos | Desconexão/reconexão, adição/remoção via menu e retorno ao mapa não causam crash, entradas presas ou corrupção de status. |
| F14 | HUD | Estado visível por jogador e informação de equipe, sem sobreposição e sem indexação inválida. |
| F15 | Compatibilidade solo | Controles, física, câmera, progresso e HUD de um jogador continuam funcionando como baseline. |
| F16 | Save | Abrir save do upstream e alternar solo/co-op sem corrupção de progresso nem bônus atribuídos ao jogador errado. |

## 4. Decisões pendentes de design

Antes de substituir comportamento existente, definir com Ozi:
1. **Aparência:** P2 por cor/acessório, indicador permanente ou combinação.
2. **Entrada:** CO-OP como opção do menu principal, seleção antes da fase, ou participação via pausa. É desejável seletor explícito; não retirar hotplug até medir efeitos.
3. **Separação:** restringir borda de câmera, permitir retorno voluntário, ou combinação. Priorizar não prender jogadores, especialmente em autoscroll.
4. **Respawn:** imediato por ação (nativo), cooldown ou mecânica cooperativa própria. Posição segura e proteção temporária devem ser testadas; nenhum sistema novo de vidas sem aprovação.
5. **Chegada à meta:** uma chegada suficiente ou aguardar jogadores vivos, com tratamento de ausentes.
6. **Física entre jogadores:** colisão nativa, atravessar, ou interações cooperativas específicas. Não mudar antes de testes.
7. **Mundo:** seleção de fases pelo P1 ou controle combinado; preservar a navegação original inicialmente.

O objetivo não é decidir detalhes prematuramente: as primeiras alterações devem estabilizar o que já existe.

## 5. Plano incremental

| Etapa | Trabalho | Condição de saída |
|---|---|---|
| 0 — Baseline | Clonar com submódulos, build Debug sem alterações, registro dos testes existentes e de sessão solo/dupla. | Binário executado, versão/commit/ambiente registrados; falhas existentes reproduzidas. |
| 1 — Integridade | Corrigir inconsistências de número de usuários/estado/entidades; entradas e remoções; limite inicial de dois. | Testes F02, F13, F14 e F15 passam; nenhuma regressão básica. |
| 2 — Entrada e identidade | Fluxo claro de seleção solo/co-op, mapeamento por jogador, identificadores visuais. | F01, F02, F03, F14. |
| 3 — Spawn e câmera | Spawn seguro, zoom confortável e política de distância; modos de câmera e autoscroll testados. | F04, F05, F06, F11. |
| 4 — Mecânicas e progressão | Morte/retorno, checkpoint, portas, metas, estados e save. | F07–F12, F16. |
| 5 — Validação | Campanha, chefes, diversos tipos de controle, regressão solo e performance. | Matriz de teste preenchida; nenhuma falha crítica aberta. |

Cada etapa deve ter commits pequenos e rastreáveis, acompanhados de teste. Não fazer merge em master automaticamente.

## 6. Matriz de testes de baseline

Todos os resultados começam como **PENDENTE**; nada foi executado nesta análise. Registrar OS, dispositivo, commit, fase, passos, esperado, observado, log e eventual issue upstream.

| Teste | Cenário | Resultado esperado |
|---|---|---|
| T01 | Partida solo do início até concluir nível | Mesma experiência do original, save carregável. |
| T02 | Dois gamepads reconhecidos | P1 e P2 independentes; nenhum input cruzado. |
| T03 | Teclado + gamepad | Entrada simultânea e independente. |
| T04 | Um teclado com dois mapeamentos | Sem conflitos de teclas; testar ghosting físico separadamente. |
| T05 | Conectar 3º controle no modo de dois jogadores | Não criar terceiro participante; controle extra não derruba sessão. |
| T06 | Remover/reconectar P2 durante fase e mapa | Sem crash ou input preso, HUD coerente. |
| T07 | Adicionar jogador via menu durante fase e mapa | Estado sincronizado; verificar reprodução de #3808. |
| T08 | Separar horizontal/verticalmente | Enquadramento legível; sem extrapolar setor ou travar. |
| T09 | Autoscroll e câmera programada | Nenhuma alteração indevida de trajetória; recuperar jogador com política definida. |
| T10 | Coletar um bonus com P1; P2 sofre dano | Só o estado individual correto é alterado. |
| T11 | Ambos coletam a mesma moeda/bloco | Única recompensa por coleta/acionamento, estado compartilhado correto. |
| T12 | P1 morre com P2 vivo e vice-versa | Retorno funcional, sem reinício da partida. |
| T13 | Ambos morrem juntos | Reinício único, sem travamento. |
| T14 | Checkpoint ativado por P2, ambos morrem | Reinício no checkpoint conforme regras. |
| T15 | Porta/setor acionado por P2 | Transição coerente para os dois, sem spawn inválido. |
| T16 | Meta alcançada por P1, P2 morto/atrasado | Conclusão coerente conforme regra aprovada, sem softlock. |
| T17 | Chefe e scripts com condição sobre Tux | Mecânicas continuam possíveis, sem erros de script. |
| T18 | Salvar com 2, reabrir solo e voltar a 2 | Progresso íntegro, vetores e HUD consistentes. |
| T19 | Resoluções e proporções distintas | Câmera/HUD legíveis, sem sobreposição inesperada. |
| T20 | Ciclo longa duração de join/leave | Sem crash, use-after-free, estado inválido ou aumento anormal de memória. |

## 7. Setup de desenvolvimento

O fork está em https://github.com/OzemirElion/SupertuxON. No computador local, usar os requisitos de [INSTALL.md](https://github.com/SuperTux/supertux/blob/01113f60a5935d922714a4b76c1dae11f1608873/INSTALL.md) da versão fixada. Não desabilitar validação TLS para contornar problemas de acesso.

```bash
git clone --recurse-submodules https://github.com/OzemirElion/SupertuxON.git
cd SupertuxON
git switch feature/local-coop
git remote add upstream https://github.com/SuperTux/supertux.git
git submodule update --init --recursive
git rev-parse HEAD
cmake -S . -B build -DCMAKE_BUILD_TYPE=Debug
cmake --build build --parallel
```

Executar `./build/supertux2` em Linux/macOS se o alvo for produzido nesse local. No Windows o caminho depende do gerador/configuração; seguir INSTALL.md (Visual Studio/vcpkg ou MSYS2). Para habilitar os testes existentes com GoogleTest instalado:

```bash
cmake -S . -B build -DCMAKE_BUILD_TYPE=Debug -DBUILD_TESTS=ON
cmake --build build --parallel
ctest --test-dir build --output-on-failure
```

Prerequisitos e comandos são transcritos/adaptados da configuração oficial, ainda não executados. A compatibilidade com macOS Ventura/Intel do ambiente pessoal do desenvolvedor precisa ser testada; não presumir que as dependências mais recentes do Homebrew sejam compatíveis. Evitar instalar dependências ou atualizar o SO antes de identificar o ambiente escolhido.

## 8. Definition of Done (v1)

- Duas pessoas podem jogar fases originais na mesma tela com controles independentes.
- Jogadores são identificáveis, câmera não torna a jogabilidade impraticável e retornos não deixam a sessão travada.
- Morte individual, derrota coletiva e transições são consistentes.
- Salvar e carregar progresso não causa perda de dados.
- Nenhum crash reproduzível crítico nos testes definidos; regressão solo validada.
- Código documentado, revisável, com mudanças limitadas à branch e commits verificáveis.
