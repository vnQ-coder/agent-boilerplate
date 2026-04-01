/**
 * Mastra Agent — Best for: TypeScript-first, MCP-native, production apps.
 *
 * Key strengths:
 * - TypeScript-first (full type safety)
 * - Native MCP support
 * - Integrates with Next.js / Remix out of the box
 * - Built-in workflows, memory, and sync engine
 */
import { Agent, createTool } from "@mastra/core";
import { MCPClient } from "@mastra/mcp";
import Anthropic from "@anthropic-ai/sdk";
import { z } from "zod";
import * as dotenv from "dotenv";

dotenv.config();

// ── MCP Client (connects to any MCP server) ───────────────────────────────────
const mcpClient = new MCPClient({
  servers: {
    filesystem: {
      command: "npx",
      args: ["-y", "@modelcontextprotocol/server-filesystem", process.cwd()],
    },
    github: {
      command: "npx",
      args: ["-y", "@modelcontextprotocol/server-github"],
      env: { GITHUB_PERSONAL_ACCESS_TOKEN: process.env.GITHUB_TOKEN! },
    },
  },
});

// ── Custom tools ──────────────────────────────────────────────────────────────
const webSearchTool = createTool({
  id: "web-search",
  description: "Search the web for current information.",
  inputSchema: z.object({
    query: z.string().describe("Search query"),
    numResults: z.number().optional().default(5),
  }),
  execute: async ({ context }) => {
    // Wire up Tavily, Brave, or Serper here
    return { results: [`Search results for: ${context.query}`] };
  },
});

const calculatorTool = createTool({
  id: "calculator",
  description: "Evaluate math expressions.",
  inputSchema: z.object({
    expression: z.string().describe("Math expression to evaluate"),
  }),
  execute: async ({ context }) => {
    try {
      const result = Function(`"use strict"; return (${context.expression})`)();
      return { result: String(result) };
    } catch (e) {
      return { error: String(e) };
    }
  },
});

// ── Agent ─────────────────────────────────────────────────────────────────────
const researchAgent = new Agent({
  name: "Research Agent",
  instructions: `You are a research specialist. Use tools to find accurate, up-to-date information.
Always cite sources and structure your output clearly.`,
  model: {
    provider: "ANTHROPIC",
    name: "claude-opus-4-6",
    apiKey: process.env.ANTHROPIC_API_KEY!,
  },
  tools: {
    webSearch: webSearchTool,
    calculator: calculatorTool,
  },
});

// ── Multi-agent with handoffs ─────────────────────────────────────────────────
const writerAgent = new Agent({
  name: "Writer Agent",
  instructions: "You are a professional technical writer. Produce clear, well-structured documents.",
  model: {
    provider: "ANTHROPIC",
    name: "claude-sonnet-4-6",
    apiKey: process.env.ANTHROPIC_API_KEY!,
  },
  tools: {},
});

// ── Runner ────────────────────────────────────────────────────────────────────
async function runAgent(query: string): Promise<string> {
  // Get MCP tools and merge with custom tools
  const mcpTools = await mcpClient.getTools();

  const agentWithMCP = new Agent({
    name: "Full Agent",
    instructions: researchAgent.instructions,
    model: researchAgent.model,
    tools: {
      ...researchAgent.tools,
      ...mcpTools,
    },
  });

  const result = await agentWithMCP.generate(query);
  return result.text;
}

// ── Main ──────────────────────────────────────────────────────────────────────
if (require.main === module) {
  const query = process.argv[2] || "What are the top 3 TypeScript agent frameworks in 2026?";
  runAgent(query).then(console.log).catch(console.error);
}

export { researchAgent, writerAgent, runAgent };
