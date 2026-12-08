# Sócio Digital: Copiloto de Gestão Fiscal para Pequenos Negócios

> **Desmistificando a contabilidade e a regularização de MEIs e MEs com IA**  
> **Residência em Inteligência Artificial (RES-IA) — Grupo 08**  
> Documentação oficial e portal do projeto para o Challenge 2.

[![GitHub Pages](https://img.shields.io/badge/GitHub%20Pages-Ativo-success?style=flat&logo=github)](https://sociodigital-official.github.io/RES-IA-Challenge-2/)
[![GitHub Repo](https://img.shields.io/badge/Repositório-SocioDigital--Official%2FRES--IA--Challenge--2-blue?style=flat&logo=github)](https://github.com/SocioDigital-Official/RES-IA-Challenge-2)
[![Grupo](https://img.shields.io/badge/Grupo-08-orange?style=flat)](#divisao-da-equipe)
[![Entregável PDF](https://img.shields.io/badge/Entregável-PDF%20da%20Semana-red?style=flat)](entrega/entregaveis-challenge-2-grupo-08-final.pdf ':ignore')

---

## Sobre o Projeto

O **Sócio Digital** é um copiloto inteligente voltado para microempreendedores individuais (MEIs) e donos de microempresas (MEs). No Brasil, entre 95% e 99% das empresas ativas são pequenos negócios cujos proprietários não tiveram acesso à educação contábil e tributária, tornando-se reféns de uma "caixa preta" e vivendo sob o terror constante de multas fiscais.

A solução recebe dados sobre a empresa (atividade, faturamento, regime e pendências), esclarece obrigações fiscais em linguagem humana, sugere ações práticas de regularização ou abertura e mantém um painel centralizado para acompanhamento contínuo da saúde fiscal do negócio.

---

## Divisão da Equipe (Grupo 08)

| Papel / Frente | Integrante | Responsabilidades e Foco Principal |
| :--- | :--- | :--- |
| **Engenheiro de Dados & Dev** | **Lucas** | Ingestão de dados fiscais (CNAEs, tabelas do Simples Nacional), desenvolvimento da API e painel de monitoramento. |
| **Cientista de Dados** | **Jhessica** | Modelagem do RAG factual com legislação tributária, extração de entidades fiscais e avaliação de fidelidade. |
| **Arquitetura de Soluções** | **Clara e Nasser** | Topologia da arquitetura, contratos de serviço, modelo de dados do painel e requisitos não funcionais. |
| **Ops (DevOps & MLOps)** | **Ingrid** | Esteiras de CI/CD, governança de dados e modelos (DVC/MLflow), infraestrutura e automação do GitHub Pages. |

---

## Fluxo de Colaboração entre as Frentes

```mermaid
flowchart LR
    Lucas["Eng. de Dados & Dev\n(Lucas)"]
    DataScientist["Cientista de Dados\n(Jhessica)"]
    Arquiteto["Arquitetura\n(Clara e Nasser)"]
    Ingrid["Ops / MLOps\n(Ingrid)"]

    Arquiteto -->|Diretrizes e Padrões| Lucas
    Arquiteto -->|Arquitetura de Solução| Ingrid
    Lucas -->|Datasets Fiscais e CNAEs| DataScientist
    DataScientist -->|Pipeline de RAG e Modelos| Ingrid
    Lucas -->|Serviços e Dashboard| Ingrid
    Ingrid -->|CI/CD, Deploy & Monitoramento| Producao["Produção / GitHub Pages"]
```

---

## Navegação da Documentação

- **[Pacote de Definição do Projeto](projeto/definicao-projeto.md)**: Cenário, definição do problema, stakeholders, personas, requisitos funcionais/não funcionais, riscos e métricas.
- **[Guiding Questions e Conceito](projeto/guiding-questions.md)**: Fundamentação conceitual de qualidade de vida, análise das questões norteadoras e fluxo consultivo sem diagnóstico clínico/contábil.
- **[Arquitetura e Engenharia](arquitetura/arquitetura.md)**: Diretrizes de arquitetura (Clara e Nasser) e engenharia de dados/backend (Lucas).
- **[Guia de Execução com DeepSeek](guia-deepseek.md)**: Passo a passo da stack oficial em produção (DeepSeek, serviço próprio de embeddings, Qdrant e Docker Compose).
- **[Assistente Multimodal](arquitetura/multimodal-limitacoes-e-mitigacoes.md)**: Fluxo ponta a ponta de texto, imagem de guia DAS e PDF da DASN-SIMEI.
- **[Mapeamento de Entregas da Equipe](projeto/status-entregas-equipe.md)**: Visão detalhada dos módulos implementados por frente.
- **[DevOps e MLOps](arquitetura/devops-mlops.md)**: Práticas de governança, automação de CI/CD e infraestrutura (Ingrid).
- **[Equipe e Atribuições](projeto/equipe.md)**: Detalhamento de cada papel e modelo de colaboração.
- **[Metodologia e Entregas](projeto/metodologia.md)**: Scrum adaptado, git flow e critérios de aceitação.
- **[Entregável End-to-End (PDF)](entrega/entrega-aplicacao-end-to-end-2026-12-07.pdf ':ignore')**: Documento da aplicação funcional end-to-end com demonstração real.
- **[Baixar Entregável da Semana (PDF)](entrega/entregaveis-challenge-2-grupo-08-final.pdf ':ignore')**: Documento consolidado da semana (4 páginas) com o nome de todos os integrantes.

---

## Links e Acessos Rápidos

- **Portal GitHub Pages:** [https://sociodigital-official.github.io/RES-IA-Challenge-2/](https://sociodigital-official.github.io/RES-IA-Challenge-2/)
- **Repositório do Projeto:** [https://github.com/SocioDigital-Official/RES-IA-Challenge-2](https://github.com/SocioDigital-Official/RES-IA-Challenge-2)
