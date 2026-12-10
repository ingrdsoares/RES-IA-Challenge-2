# Capivara do Sócio Digital

O componente `src/components/Mascote.tsx` lê as imagens desta pasta (a lógica fica em `src/components/mascote-fonte.ts`).

Cada pose tem dois arquivos, quadrados e com fundo transparente:

- `<pose>.webp`: animação a 24 fps que toca **uma vez** e para no último quadro;
- `<pose>.png`: o primeiro quadro, com o mesmo enquadramento. Aparece enquanto o WebP baixa e para quem pede menos movimento (`prefers-reduced-motion`).

A cada vez que a capivara aparece, o componente cria um object URL novo a partir do WebP já baixado, e o gesto recomeça sem baixar o arquivo de novo.

| Pose | Onde aparece |
| --- | --- |
| `tablet` | Landing, ao lado da prévia (400 px). Também é usada na consulta em andamento (`lendo`) |
| `pasta` | Capa da tela de acesso (576 px) |
| `acenando` | Boas-vindas do Assistente fiscal |
| `paciente` | Consulta demorando mais que o normal |
| `cadastro` | Cadastre sua empresa |
| `relaxando` | Visão geral sem pendências |
| `lupa` | Biblioteca e histórico do assistente sem resultado |
| `leao` | Situação fiscal sem evidências |
| `quadro` | Tarefas e obrigações sem registros (256 px) |
| `comemorando` | Aviso "Tarefa concluída." |

As demais têm 320 px. O tamanho é cerca de 2× o maior tamanho exibido, para telas de alta densidade; qualidade 85 e transparência sem perda.

## Como regenerar

As animações saíram do Google Flow (imagem para vídeo), a partir das poses paradas geradas no Draw Things com FLUX.2 klein. A conversão roda localmente num Mac, na pasta `socio-mascote/pipeline` (fora deste repositório):

1. `preparar.sh` extrai os vídeos do zip, os quadros (`extrair.swift`, AVFoundation) e as máscaras do personagem (`mascara.swift`, recorte de sujeito do Vision, macOS 14+).
2. `gerar_todas.sh` roda `recortar.py` em cada pose: suaviza a máscara entre quadros vizinhos, recorta todas com a mesma caixa, exporta o WebP e o PNG do primeiro quadro, e confere tudo com `verificar.py` (quadros, `loop=1`, transparência e tamanho: até 3 MB para 4 s e até 4 MB para 8 s).
