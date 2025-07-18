from langchain.chat_models import init_chat_model
from langchain_core.messages import HumanMessage, AIMessage, SystemMessage, ToolMessage
import os
from dotenv import load_dotenv
from tools import all_tools
from groq import RateLimitError, APIStatusError
import json
import threading
from langchain.globals import set_verbose
import time

load_dotenv()

# Sets lanchain verbose variable to true to print important chain events
set_verbose(True)

# Load in the meta info to be used later
with open("meta_info.json", "r") as f:
    meta_info = json.load(f)

# Create a list of commonly used llms to avoid having to reinitialize at agent creation

# Temporary initialize llms as None to avoid PyLance warning
base_llms = []
backup_llms = []
fast_llms = []

# Assigns the llms in parallel using threads
def init_and_store_model(varname, *args, **kwargs):
    globals()[varname].append(init_chat_model(*args, **kwargs))

def init_and_store_model(varname, *args, **kwargs):
    globals()[varname].append(init_chat_model(*args, **kwargs))

i = 1
threads = []
while f"GROQ_API_KEY_{i}" in os.environ:
    threads.append(threading.Thread(target=init_and_store_model, args=("base_llms", "meta-llama/llama-4-maverick-17b-128e-instruct"), kwargs={"model_provider": "groq", "api_key": os.getenv(f"GROQ_API_KEY_{i}")}))
    threads.append(threading.Thread(target=init_and_store_model, args=("backup_llms", "meta-llama/llama-4-scout-17b-16e-instruct"), kwargs={"model_provider": "groq", "api_key": os.getenv(f"GROQ_API_KEY_{i}")}))
    threads.append(threading.Thread(target=init_and_store_model, args=("fast_llms", "llama-3.1-8b-instant"), kwargs={"model_provider": "groq", "api_key": os.getenv(f"GROQ_API_KEY_{i}")}))

    i += 1

for t in threads: t.start()
for t in threads: t.join()

model_registry = {
    "base": base_llms,
    "backup": backup_llms,
    "fast": fast_llms
}

message_type_registry = {
    "user": HumanMessage,
    "assistant": AIMessage,
    "system": SystemMessage,
    "tool": ToolMessage
}

api_key_registry = {
    "groq": "GROQ_API_KEY",
    "openai": "OPENAI_API_KEY",
    "google_genai": "GOOGLE_API_KEY",
    "anthropic": "ANTHROPIC_API_KEY"
}


# Function to convert a duration string (e.g., "1h30m15s") to seconds to handle rate limit errors
def parse_duration_to_seconds(duration):
    hours = minutes = seconds = 0

    if 'h' in duration:
        h_part, duration = duration.split('h', 1)
        hours = int(h_part)

    if 'm' in duration:
        m_part, duration = duration.split('m', 1)
        minutes = int(m_part)

    if 's' in duration:
        seconds = float(duration.rstrip('s'))

    return hours * 3600 + minutes * 60 + seconds


# Function to try invoking the model and automatically handle errors such as rate limits
def try_model_invocation(messages, model_name, max_retries, max_wait_time, verbose=0):
    response = None

    # Retries a maximimum of max_retries times to avoid getting stuck in an infinite loop
    for _ in range(max_retries):
        i = 1

        # Creates a list to store the lengths of times needed to wait before retrying
        retry_after_times = []

        # Loops through each model in the registry for the specified model name and tries each one
        for model in model_registry[model_name]:
            try:
                response = model.invoke(messages)
            except RateLimitError as e:
                if verbose > 0:
                    print("WARNING: RateLimitError - retrying with a different API key")

                if hasattr(e, "response") and hasattr(e.response, "json"):
                    try:
                        error_info = e.response.json()
                        retry_after = (error_info["error"]["message"].split("Please try again in "))[-1].split(". Need more tokens?")[0]
                        retry_after_times.append(parse_duration_to_seconds(retry_after))
                        # print("Retry after:", retry_after, parse_duration_to_seconds(retry_after))
                    except Exception as parse_error:
                        print("ERROR: Could not parse JSON:", parse_error)

            i += 1

            if response is not None:
                break
            
        if response is not None:
            break

        if len(retry_after_times) > 0 and (min(retry_after_times) <= max_wait_time or max_wait_time < 0):
            if verbose > 0:
                print(f"WARNING: Waiting {round(min(retry_after_times), 3)}s before retrying LLM invocation")
            time.sleep(min(retry_after_times))
        elif len(retry_after_times) > 0:
            if verbose > 0:
                print(f"WARNING: Cannot wait for {round(min(retry_after_times), 3)}s")


    if response is None:
        response = SystemMessage("WARNING: Could not receive model output")
        if verbose > 0:
            print("WARNING: Could not receive model output")

    return response


class ModelWrapper:
    def __init__(self, sys_prompt="", memory=None, model="base", model_provider="groq", tools_access=False, max_messages=-1, max_tokens=-1, memory_buffer=2, summarize_memory=True):
        temp_memory = []
        temp_memory.append(SystemMessage(sys_prompt)) if sys_prompt else None
        temp_memory += [message_type_registry.get(msg["role"])(msg["content"]) for msg in memory] if memory is not None else []
        
        self.memory = temp_memory

        self.has_sys_prompt = sys_prompt != "" and sys_prompt is not None

        self.model = model
        self.model_provider = model_provider
        self.tools_access = tools_access

        self.max_messages = max_messages
        self.max_tokens = max_tokens
        self.memory_buffer = memory_buffer

        self.summarize_meory = summarize_memory

    def add_memory(self, role, content):
        new_memory = message_type_registry.get(role)(content)
        self.memory.append(new_memory)

    def add_memories(self, new_memories):
        self.memory += new_memories

    def format_memory(self):
        reversed_message_type_registry = {value: key for key, value in message_type_registry.items()}
        formatted_memory = [{(reversed_message_type_registry[type(message)] if type(message) in reversed_message_type_registry.keys() else "other"): vars(message)} for message in self.memory]
        return formatted_memory
    
    def format_memory_simple(self):
        reversed_message_type_registry = {value: key for key, value in message_type_registry.items()}
        reversed_message_type_registry[ToolMessage] = "system"
        formatted_memory = [{"role": (reversed_message_type_registry[type(message)] if type(message) in reversed_message_type_registry.keys() else "system"), "content": vars(message)["content"]} for message in self.memory]
        return formatted_memory

    def compact_memory(self):
        new_memory = self.memory[-self.memory_buffer:]

        if self.summarize_meory:
            summarizer_memory = self.memory[:-self.memory_buffer] + [HumanMessage(''.join(meta_info["summarizing_prompt"]))]
            summary = self.llm.invoke(summarizer_memory)
            print("MEMORY SUMMARIZED")

            new_memory = summary + new_memory

        if self.has_sys_prompt:
            new_memory = self.memory[0] + new_memory

        self.memory = new_memory.messages

        print("MEMORY COMPACTED")

    def call_model(self, content="", store_prompt=True, store_response=True, prompt_role="user"):
        prompt = message_type_registry.get(prompt_role)(content) if content != "" and content is not None else None
        messages = self.memory + ([prompt] if prompt is not None else [])

        response = try_model_invocation(messages, self.model, max_retries=10, max_wait_time=-1)

        if response is not None and type(response) == AIMessage:
            usage_metadata = response.usage_metadata
            memory_tokens = usage_metadata["input_tokens"]

            if store_prompt and prompt is not None:
                self.memory.append(prompt)
            if store_response:
                self.memory.append(response)
                memory_tokens += usage_metadata["output_tokens"]

            if (memory_tokens > self.max_tokens and self.max_tokens > 0) or (len(self.memory) > self.max_messages and self.max_messages > 0):
                self.compact_memory()


        return response
