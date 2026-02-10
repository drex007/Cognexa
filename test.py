from litellm import completion

# Define the messages in the standard OpenAI chat format
messages = [
    {"role": "user", "content": "Hello, how are you?"}
]

# Example 1: Call an OpenAI model
response_openai = completion(
    model="gpt-3.5-turbo",
    messages=messages
)
print(f"OpenAI Response: {response_openai.choices[0].message.content}")

# Example 2: Call an Anthropic model (requires ANTHROPIC_API_KEY)
response_claude = completion(
    model="claude-2",
    messages=messages
)
print(f"Anthropic Response: {response_claude.choices[0].message.content}")

# Example 3: Call a local Ollama model (requires Ollama to be running)
# response_ollama = completion(
#     model="ollama/llama2",
#     messages=messages,
#     api_base="http://localhost:11434"
# )
# print(f"Ollama Response: {response_ollama.choices[0].message.content}")


from openai.error import OpenAIError
from litellm import completion

try:
    response = completion(model="claude-instant-1", messages=[{"role": "user", "content": "Hey!"}])
except OpenAIError as e:
    print(f"An API error occurred: {e}")
