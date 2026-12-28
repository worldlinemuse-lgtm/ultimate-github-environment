export const PROVIDERS = Object.freeze([
  {id:'groq', name:'GroqCloud',model:'openai/gpt-oss-20b',window:'Minute / day',transport:'OpenAI-compatible',kind:'key'},
  {id:'openrouter',name:'OpenRouter Free',model:'openrouter/free',window:'Minute / day',transport:'OpenAI-compatible',kind:'key'},
  {id:'gemini',name:'Google Gemini API',model:'gemini-2.5-flash-lite',window:'Minute / day',transport:'Gemini REST',kind:'key'},
  {id:'cloudflare',name:'Cloudflare Workers AI',model:'@cf/meta/llama-3.1-8b-instruct-fp8',window:'Daily',transport:'Workers AI REST',kind:'key+account'},
  {id:'mistral',name:'Mistral Studio Free',model:'mistral-small-latest',window:'Recurring rate windows',transport:'OpenAI-compatible',kind:'key'},
  {id:'ollama',name:'Ollama Cloud Free',model:'',window:'Monthly',transport:'OpenAI-compatible',kind:'key'},
  {id:'huggingface',name:'Hugging Face Inference Providers',model:'',window:'Monthly',transport:'OpenAI-compatible',kind:'key'},
  {id:'aion',name:'Aion Labs Free',model:'aion-labs/aion-3.5',window:'Minute / day',transport:'OpenAI-compatible',kind:'key'}
]);

export const providerById=id=>PROVIDERS.find(p=>p.id===id)||null;
