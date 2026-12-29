# Requirement: Environment-Based Dynamic LLM API Key Management

I want to manage all LLM API keys through the backend .env file.

Do not implement frontend API key entry or database storage for API keys.

## 1. Environment Configuration

Support these environment variables:

LLM_PROVIDER=ollama
LLM_MODEL=qwen3.5:4b

OLLAMA_BASE_URL=http://host.docker.internal:11434

GEMINI_API_KEY=
ANTHROPIC_API_KEY=
OPENAI_API_KEY=
GROQ_API_KEY=
OPENROUTER_API_KEY=

All API keys must be loaded using Python environment configuration, such as python-dotenv or the existing configuration management system.

## 2. Frontend Requirements

Create an LLM Settings page.

The frontend should allow users to select:

- Ollama
- Google Gemini
- Anthropic Claude
- OpenAI
- Groq
- OpenRouter
- Custom OpenAI-Compatible API

Allow users to configure:

- Provider
- Model name
- Base URL where applicable
- Temperature
- Maximum tokens

Do not ask users to enter API keys through the frontend.

Do not expose environment variables or API keys through frontend API responses.

## 3. Backend Requirements

Create a centralized LLM configuration manager.

It should:

1. Read provider credentials from .env.
2. Validate whether the selected provider has the required API key.
3. Read the selected model and endpoint.
4. Initialize the selected provider using LLMFactory.
5. Return clear errors when a key is missing.
6. Keep provider implementations independent.

## 4. Dynamic Switching

When the user changes the provider from the frontend:

- Update the active provider and model configuration.
- Use the corresponding API key from the environment.
- Apply the new configuration to subsequent requests.
- Do not require source-code modifications.
- Do not require a backend restart for switching between already configured providers.

For provider switching, maintain the active provider/model configuration in the backend application state or the existing configuration database. Do not store API keys in that database.

## 5. Security

- Never expose API keys to the frontend.
- Never print API keys in logs.
- Never commit .env to GitHub.
- Add .env to .gitignore.
- Provide a .env.example with empty API key placeholders.
- Validate missing API keys before initializing a provider.

## 6. Docker Support

Ensure the backend Docker container receives the environment variables securely.

Use Docker Compose env_file or an appropriate environment injection mechanism.

Do not copy .env into the Docker image through the Dockerfile.

## 7. Acceptance Criteria

I should be able to:

1. Add multiple API keys to .env once.
2. Start the application.
3. Open the LLM Settings page.
4. Select Gemini, Claude, OpenAI, Groq or Ollama.
5. Select the desired model.
6. Test the connection.
7. Save the selection.
8. Run the existing DevOps troubleshooting agent using the selected provider.

All existing troubleshooting functionality must remain unchanged.
