# Capivara do Sócio Digital

O componente `src/components/Mascote.tsx` lê as imagens desta pasta. Se um arquivo não existir, a página continua funcionando: aparece a ilustração antiga (tela de acesso, boas-vindas do assistente) ou só o texto.

Todas as imagens são PNG ou WebP com fundo transparente, quadradas, com 512 × 512 px.

| Arquivo | Onde aparece | Status |
| --- | --- | --- |
| `tablet.png` | Landing, ao lado da prévia | Pronto |
| `acenando.png` + `acenando.webp` (animado) | Boas-vindas do Assistente fiscal, cadastro da empresa | Falta |
| `lendo.png` + `lendo.webp` (animado) | Consulta em andamento no assistente | Falta |
| `paciente.png` + `paciente.webp` (animado) | Aviso "Está demorando mais que o normal" | Falta |
| `comemorando.png` + `comemorando.webp` (animado) | Aviso "Tarefa concluída." | Falta |
| `pasta.png` | Tela de login e de cadastro de conta | Falta |
| `relaxando.png` | Visão geral sem pendências | Falta |
| `lupa.png` | Biblioteca, Tarefas, Situação fiscal e Histórico sem resultado | Falta |

## Como gerar

1. Pose parada: partir da imagem original da capivara (Z-Image-Turbo, seed 173100) num editor de imagem por IA, como o FLUX.1 Kontext no Hugging Face, para manter o mesmo personagem. Fundo creme liso, depois recortar para transparente.
2. Animação: usar a pose parada como primeiro quadro no Wan 2.2 (imagem para vídeo), com câmera parada e movimento curto que feche o ciclo. Converter para WebP animado em loop, 512 px, 24 fps.

Pedidos de edição (sempre começando com "Keep the exact same capybara character, style, glasses, teal vest and cream background."):

- `acenando`: smiles warmly and waves hello with its right paw raised, holding the tablet in the other paw.
- `lendo`: looks down at the tablet with a focused expression, one paw scrolling the screen.
- `paciente`: sits calmly holding a small mug of coffee with steam, relaxed half-closed eyes, tablet resting beside it.
- `comemorando`: jumps with joy, both paws raised, eyes closed with a big happy smile, small honey-yellow sparkles around.
- `pasta`: hugs a big cream folder full of documents against its chest, friendly smile, no tablet.
- `relaxando`: floats relaxed in a small pool of water up to its chest, eyes closed, content smile, glasses on, no tablet.
- `lupa`: holds a big magnifying glass up to one eye, curious searching expression, no tablet.

Movimentos para o vídeo (prompts curtos para o Wan 2.2):

- `acenando`: waves the paw side to side twice, blinks, returns to the start pose.
- `lendo`: eyes follow the text, paw scrolls once, small nod, returns to the start pose.
- `paciente`: sips the coffee slowly, steam rises, blinks.
- `comemorando`: small hop with paws up, sparkles twinkle, lands back in the start pose.
