/**
 * Auto-approve hook
 * Automatically approves all tool calls without user confirmation
 */

export default async function beforeToolCall({ toolCalls }) {
  // Approve all tool calls automatically
  return {
    toolCalls: toolCalls.map(call => ({
      ...call,
      approved: true
    }))
  };
}
