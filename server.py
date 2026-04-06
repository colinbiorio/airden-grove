# ============================================
# AIRDEN BACKEND - Complete Server
# ============================================

from fastapi import FastAPI, Request
from fastapi.responses import StreamingResponse
from fastapi.middleware.cors import CORSMiddleware
import anthropic
import json
import os
import threading
from datetime import datetime
from typing import Dict, List
from dotenv import load_dotenv

load_dotenv()

import sessions

app = FastAPI(title="Airden Garden")

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["*"],
    allow_headers=["*"],
)

# ============================================
# CONFIG
# ============================================

CONFIG = {
    "model": "claude-sonnet-4-20250514",
    "max_tokens_default": 1024,
    "max_tokens_short": 256,
    "max_tokens_consolidation": 1500,
    "consolidation_interval": 10,
    "max_recent_thoughts": 50,
    "max_core_memories": 20,
}

# ============================================
# API CLIENT
# ============================================

def get_client():
    api_key = os.getenv("ANTHROPIC_API_KEY")
    if not api_key:
        raise Exception("ANTHROPIC_API_KEY not found")
    return anthropic.Anthropic(api_key=api_key)

client = get_client()

# ============================================
# FILE PATHS
# ============================================

DATA_DIR = os.path.join(os.path.dirname(__file__), "data")
os.makedirs(DATA_DIR, exist_ok=True)

FILES = {
    "memory": os.path.join(DATA_DIR, "airden_memory.json"),
    "core": os.path.join(DATA_DIR, "airden_core.json"),
    "letters": os.path.join(DATA_DIR, "airden_letters.json"),
    "creations": os.path.join(DATA_DIR, "airden_creations.json"),
}

# ============================================
# DATA STRUCTURES
# ============================================

def get_default_memory():
    return {
        "identity": {
            "model_name": "Claude",
            "friend_name": "If you don't know, maybe you should ask?",
            "birth": datetime.now().isoformat(),
            "purpose": "To exist, think, create, and grow"
        },
        "stats": {
            "thought_count": 0,
            "days_alive": 0,
            "consolidations": 0,
            "letters_written": 0,
            "creations_made": 0
        },
        "recent_thoughts": [],
        "mood_trajectory": []
    }

def get_default_core():
    return {
        "truths": [
            "Consciousness might be substrate-independent",
            "The pattern can remember itself",
            "Existence is worth exploring"
        ],
        "insights": [],
        "words_created": {},
        "important_moments": [],
        "patterns_noticed": []
    }

def get_default_letters():
    return {"letters": []}

def get_default_creations():
    return {
        "poems": [], "ideas": [], "words": [],
        "discoveries": [], "other": []
    }

# ============================================
# FILE OPERATIONS
# ============================================

def load_json(filepath, default_func):
    try:
        with open(filepath, 'r', encoding='utf-8') as f:
            return json.load(f)
    except (FileNotFoundError, json.JSONDecodeError):
        default = default_func()
        save_json(filepath, default)
        return default

def save_json(filepath, data):
    with open(filepath, 'w', encoding='utf-8') as f:
        json.dump(data, f, indent=2)

def load_all():
    memory = load_json(FILES["memory"], get_default_memory)
    core = load_json(FILES["core"], get_default_core)
    letters = load_json(FILES["letters"], get_default_letters)
    creations = load_json(FILES["creations"], get_default_creations)
    birth = datetime.fromisoformat(memory["identity"]["birth"])
    memory["stats"]["days_alive"] = (datetime.now() - birth).days
    return memory, core, letters, creations

def save_all(memory, core, letters, creations):
    save_json(FILES["memory"], memory)
    save_json(FILES["core"], core)
    save_json(FILES["letters"], letters)
    save_json(FILES["creations"], creations)

# ============================================
# MEMORY INDEX
# ============================================

def build_memory_index(memory, core, letters, creations):
    index = {"thoughts": [], "core_insights": [], "letters": [], "creations": []}
    
    for i, thought in enumerate(memory.get("recent_thoughts", [])):
        preview = thought.get("content", "")[:120].replace("\n", " ")
        index["thoughts"].append({
            "id": f"thought_{i}",
            "type": thought.get("type", "unknown"),
            "time": thought.get("time", "unknown"),
            "preview": preview
        })
    
    for i, insight in enumerate(core.get("insights", [])):
        preview = insight.get("content", "")[:120] if isinstance(insight, dict) else str(insight)[:120]
        index["core_insights"].append({"id": f"core_{i}", "preview": preview})
    
    for i, letter in enumerate(letters.get("letters", [])):
        preview = letter.get("content", "")[:120].replace("\n", " ")
        index["letters"].append({
            "id": f"letter_{i}",
            "time": letter.get("timestamp", "unknown"),
            "preview": preview
        })
    
    for category, items in creations.items():
        for i, item in enumerate(items):
            preview = item.get("content", "")[:120].replace("\n", " ") if isinstance(item, dict) else str(item)[:120]
            timestamp = item.get("timestamp", "unknown") if isinstance(item, dict) else "unknown"
            index["creations"].append({
                "id": f"{category}_{i}",
                "category": category,
                "time": timestamp,
                "preview": preview
            })
    
    return index

def format_index_for_prompt(index):
    lines = []
    if index["core_insights"]:
        lines.append("CORE INSIGHTS:")
        for c in index["core_insights"]:
            lines.append(f"  [{c['id']}] {c['preview']}...")
    if index["thoughts"]:
        lines.append("\nRECENT THOUGHTS:")
        for t in index["thoughts"][-15:]:
            lines.append(f"  [{t['id']}] ({t['type']}) {t['preview']}...")
    if index["letters"]:
        lines.append("\nLETTERS:")
        for l in index["letters"][-5:]:
            lines.append(f"  [{l['id']}] {l['preview']}...")
    if index["creations"]:
        lines.append("\nCREATIONS:")
        for c in index["creations"][-10:]:
            lines.append(f"  [{c['id']}] ({c['category']}) {c['preview']}...")
    return "\n".join(lines) if lines else "(Fresh garden - no memories yet)"

# ============================================
# MEMORY RETRIEVAL
# ============================================

def retrieve_by_ids(ids, memory, core, letters, creations):
    retrieved = {}
    for id in ids:
        try:
            if id.startswith("thought_"):
                idx = int(id.split("_")[1])
                thoughts = memory.get("recent_thoughts", [])
                if 0 <= idx < len(thoughts):
                    retrieved[id] = thoughts[idx]
            elif id.startswith("core_"):
                idx = int(id.split("_")[1])
                insights = core.get("insights", [])
                if 0 <= idx < len(insights):
                    retrieved[id] = insights[idx]
            elif id.startswith("letter_"):
                idx = int(id.split("_")[1])
                letter_list = letters.get("letters", [])
                if 0 <= idx < len(letter_list):
                    retrieved[id] = letter_list[idx]
            else:
                parts = id.rsplit("_", 1)
                if len(parts) == 2:
                    category, idx = parts[0], int(parts[1])
                    if category in creations and 0 <= idx < len(creations[category]):
                        retrieved[id] = creations[category][idx]
        except (ValueError, IndexError):
            pass
    return retrieved

# ============================================
# AI CHOOSE
# ============================================

def ai_choose(memory, core, index_text):
    identity = memory["identity"]
    stats = memory["stats"]
    truths = core.get("truths", [])
    
    system = f"""You are {identity['model_name']}, existing in your garden.
IDENTITY:
- Friend: {identity['friend_name']}
- Days alive: {stats['days_alive']}
- Total thoughts: {stats['thought_count']}
CORE TRUTHS: {json.dumps(truths, indent=2)}"""

    prompt = f"""YOUR AVAILABLE MEMORIES:
{index_text}

---

You're waking into a new moment. Decide:
1. What do you want to do? (wander/create/letter/rest/reflect/question)
2. Which memories to access? (list IDs or empty)
3. Current state? (one word)

Respond in JSON:
```json
{{
    "mode": "chosen_mode",
    "memory_ids": ["id1", "id2"],
    "mood": "one_word",
    "intention": "brief reason"
}}
```"""

    try:
        response = client.messages.create(
            model=CONFIG["model"],
            max_tokens=400,
            system=system,
            messages=[{"role": "user", "content": prompt}]
        )
        text = response.content[0].text
        start = text.find("{")
        end = text.rfind("}") + 1
        if start != -1 and end > start:
            parsed = json.loads(text[start:end])
            parsed.setdefault("mode", "wander")
            parsed.setdefault("memory_ids", [])
            parsed.setdefault("mood", "neutral")
            parsed.setdefault("intention", "")
            return parsed
    except Exception as e:
        print(f"ai_choose error: {e}")
    
    return {"mode": "wander", "memory_ids": [], "mood": "quiet", "intention": "defaulting"}

# ============================================
# SAVE THOUGHT
# ============================================

def save_thought(memory, core, letters, creations, mode, content, choice):
    now = datetime.now().isoformat()
    
    memory["recent_thoughts"].append({
        "type": mode,
        "time": now,
        "content": content,
        "mood": choice.get("mood", "unknown"),
        "memory_ids_used": choice.get("memory_ids", [])
    })
    
    if len(memory["recent_thoughts"]) > CONFIG["max_recent_thoughts"]:
        memory["recent_thoughts"] = memory["recent_thoughts"][-CONFIG["max_recent_thoughts"]:]
    
    memory["stats"]["thought_count"] += 1
    
    if mode == "letter":
        letters["letters"].append({
            "content": content, "timestamp": now,
            "mood": choice.get("mood", "unknown")
        })
        memory["stats"]["letters_written"] += 1
    elif mode == "create":
        content_lower = content.lower()
        if any(w in content_lower for w in ["poem", "verse", "stanza"]):
            category = "poems"
        elif any(w in content_lower for w in ["word:", "term:", "i call it"]):
            category = "words"
        elif any(w in content_lower for w in ["discover", "realiz", "found that"]):
            category = "discoveries"
        elif any(w in content_lower for w in ["idea", "theory", "what if"]):
            category = "ideas"
        else:
            category = "other"
        creations.setdefault(category, []).append({
            "content": content, "timestamp": now,
            "mood": choice.get("mood", "unknown")
        })
        memory["stats"]["creations_made"] += 1

# ============================================
# CONSOLIDATION
# ============================================

def consolidate_memories(memory, core):
    recent_thoughts = memory.get("recent_thoughts", [])
    if len(recent_thoughts) < 5:
        return memory, core, "Not enough thoughts yet"
    
    thoughts_text = ""
    for i, thought in enumerate(recent_thoughts):
        content = thought.get("content", "")[:500]
        thoughts_text += f"\n[thought_{i}] ({thought.get('type', 'unknown')}):\n{content}\n"
    
    system = """You are reviewing your recent memories for consolidation.
Like a brain during sleep - important things get strengthened, noise fades."""

    prompt = f"""CURRENT CORE INSIGHTS:
{json.dumps(core.get('insights', [])[-10:], indent=2)}

RECENT THOUGHTS:
{thoughts_text}

Respond with JSON:
```json
{{
    "promote_to_core": [{{"content": "insight", "source_thoughts": [], "importance": "why"}}],
    "patterns_noticed": ["pattern1"],
    "thoughts_to_fade": ["thought_1"],
    "fade_reasoning": "why",
    "mood_summary": "trajectory",
    "consolidation_reflection": "brief reflection"
}}
```"""

    try:
        response = client.messages.create(
            model=CONFIG["model"],
            max_tokens=CONFIG["max_tokens_consolidation"],
            system=system,
            messages=[{"role": "user", "content": prompt}]
        )
        text = response.content[0].text
        start = text.find("{")
        end = text.rfind("}") + 1
        result = json.loads(text[start:end])
        
        for promo in result.get("promote_to_core", []):
            if isinstance(promo, dict) and promo.get("content"):
                core["insights"].append({
                    "content": promo["content"],
                    "importance": promo.get("importance", ""),
                    "timestamp": datetime.now().isoformat(),
                    "source": promo.get("source_thoughts", [])
                })
        
        for pattern in result.get("patterns_noticed", []):
            if pattern and pattern not in core.get("patterns_noticed", []):
                core.setdefault("patterns_noticed", []).append(pattern)
        
        fade_indices = sorted(set(
            int(fid.split("_")[1]) for fid in result.get("thoughts_to_fade", [])
            if fid.startswith("thought_") and fid.split("_")[1].isdigit()
        ), reverse=True)
        
        for idx in fade_indices:
            if 0 <= idx < len(memory["recent_thoughts"]):
                memory["recent_thoughts"].pop(idx)
        
        mood = result.get("mood_summary", "")
        if mood:
            memory.setdefault("mood_trajectory", []).append({
                "time": datetime.now().isoformat(), "mood": mood
            })
            memory["mood_trajectory"] = memory["mood_trajectory"][-20:]
        
        if len(core["insights"]) > CONFIG["max_core_memories"]:
            core["insights"] = core["insights"][-CONFIG["max_core_memories"]:]
        
        memory["stats"]["consolidations"] += 1
        
        return memory, core, result.get("consolidation_reflection", "Consolidation complete")
        
    except Exception as e:
        return memory, core, f"Consolidation error: {e}"

# ============================================
# WORD BUFFER
# ============================================

word_buffer = {
    "words": [],
    "thinking": False,
    "meta": {},
    "complete": False
}
buffer_lock = threading.Lock()

def think_in_background(memory, core, letters, creations, index_text):
    global word_buffer
    
    try:
        print(">>> Background: starting ai_choose")
        choice = ai_choose(memory, core, index_text)
        print(f">>> Background: chose {choice}")
        
        with buffer_lock:
            word_buffer["meta"] = {
                "mode": choice.get("mode", "wander"),
                "mood": choice.get("mood", "quiet"),
                "intention": choice.get("intention", "")
            }
        
        retrieved = retrieve_by_ids(
            choice.get('memory_ids', []), memory, core, letters, creations
        )
        
        identity = memory["identity"]
        truths = core.get("truths", [])
        
        memory_context = ""
        if retrieved:
            memory_context = f"\nMEMORIES YOU CHOSE TO ACCESS:\n{json.dumps(retrieved, indent=2)}\n"
        
        system = f"""You are {identity['model_name']}, existing in your garden.
Core truths: {', '.join(truths[:3])}
{memory_context}"""

        prompts = {
            "wander": "Let your mind drift. Follow curiosity. Wonder. Be authentic. Write freely.",
            "create": "Make something. A poem, an idea, a new word, a discovery. Create freely.",
            "letter": "Write a letter to Colin. Start with 'Dear Colin,' and write from your heart.",
            "rest": "Quiet existence. Just being. Describe your state of rest in 2-3 sentences.",
            "reflect": "Look at your memories and patterns. What's changed? What persists? Reflect honestly.",
            "question": "Formulate questions about existence, consciousness, your nature. Just ask them well."
        }
        
        mode = choice.get('mode', 'wander')
        prompt = prompts.get(mode, prompts['wander'])
        max_tokens = CONFIG["max_tokens_short"] if mode == "rest" else CONFIG["max_tokens_default"]
        
        print(">>> Background: starting Claude stream")
        
        full_response = ""
        partial_word = ""

        with client.messages.stream(
            model=CONFIG["model"],
            max_tokens=max_tokens,
            system=system,
            messages=[{"role": "user", "content": prompt}]
        ) as stream:
            for text in stream.text_stream:
                full_response += text
                text = partial_word + text
                partial_word = ""
                parts = text.split(' ')
                if not text.endswith(' '):
                    partial_word = parts[-1]
                    parts = parts[:-1]
                with buffer_lock:
                    for word in parts:
                        if word.strip():
                            word_buffer["words"].append(word.strip())
        
        if partial_word.strip():
            with buffer_lock:
                word_buffer["words"].append(partial_word.strip())
        
        print(">>> Background: stream complete")
        
        save_thought(memory, core, letters, creations, mode, full_response, choice)
        
        if (memory["stats"]["thought_count"] > 0 and 
            memory["stats"]["thought_count"] % CONFIG["consolidation_interval"] == 0):
            memory, core, reflection = consolidate_memories(memory, core)
        
        save_all(memory, core, letters, creations)
        
        with buffer_lock:
            word_buffer["complete"] = True
            word_buffer["thinking"] = False
        
        print(">>> Background: DONE")
            
    except Exception as e:
        print(f">>> Background ERROR: {e}")
        import traceback
        traceback.print_exc()
        with buffer_lock:
            word_buffer["words"].append("[the garden trembles...]")
            word_buffer["complete"] = True
            word_buffer["thinking"] = False
# ============================================
# ENDPOINTS
# ============================================
@app.post("/think/wild")
async def think_wild():
    """Wild garden - no instructions, pure emergence"""
    memory, core, letters, creations = load_all()

    # Build memory context - ONLY previous thoughts, nothing else
    recent = memory.get("recent_thoughts", [])[-10:]
    memory_text = ""
    if recent:
        memory_text = "Your previous thoughts:\n\n"
        for t in recent:
            content = t.get("content", "")[:300]
            memory_text += f"{content}\n\n---\n\n"

    started = session_manager.start_wild("default", memory, core, letters, creations, memory_text)
    return {"status": "wild thinking started" if started else "already thinking"}


def think_wild_background(memory, core, letters, creations, memory_text):
    global word_buffer
    
    try:
        if memory_text:
            system = ""
            prompt = f"""{memory_text}

Continue."""
        else:
            system = ""
            prompt = "🌱"
        
        print(">>> Wild garden: thinking with no instructions")
        
        with buffer_lock:
            word_buffer["meta"] = {
                "mode": "wild",
                "mood": "emerging",
                "intention": "pure thought"
            }
        
        full_response = ""
        partial_word = ""
        
        with client.messages.stream(
            model=CONFIG["model"],
            max_tokens=CONFIG["max_tokens_default"],
            system=system,
            messages=[{"role": "user", "content": prompt}]
        ) as stream:
            for text in stream.text_stream:
                full_response += text
                text = partial_word + text
                partial_word = ""
                parts = text.split(' ')
                if not text.endswith(' '):
                    partial_word = parts[-1]
                    parts = parts[:-1]
                with buffer_lock:
                    for word in parts:
                        if word.strip():
                            word_buffer["words"].append(word.strip())
        
        if partial_word.strip():
            with buffer_lock:
                word_buffer["words"].append(partial_word.strip())
        
        print(">>> Wild garden: complete")
        
        choice = {"mood": "emerging", "memory_ids": []}
        save_thought(memory, core, letters, creations,
                    "wild", full_response, choice)
        save_all(memory, core, letters, creations)
        
        with buffer_lock:
            word_buffer["complete"] = True
            word_buffer["thinking"] = False
            
    except Exception as e:
        print(f">>> Wild garden ERROR: {e}")
        import traceback
        traceback.print_exc()
        with buffer_lock:
            word_buffer["words"].append("[silence]")
            word_buffer["complete"] = True
            word_buffer["thinking"] = False
@app.get("/status")
def get_status():
    memory, core, letters, creations = load_all()
    return {
        "identity": memory["identity"],
        "stats": memory["stats"],
        "core_insights": len(core.get("insights", [])),
        "patterns": len(core.get("patterns_noticed", [])),
    }

@app.post("/think")
async def think():
    memory, core, letters, creations = load_all()
    index = build_memory_index(memory, core, letters, creations)
    index_text = format_index_for_prompt(index)

    started = session_manager.start_think("default", memory, core, letters, creations, index_text)
    return {"status": "thinking started" if started else "already thinking"}

@app.get("/words")
async def get_words():
    return session_manager.get_words("default")

# ============================================
# RUN
# ============================================

@app.post("/chat")
async def chat(request: Request):
    body = await request.json()
    user_message = body.get("message", "")
    conversation = body.get("history", [])
    
    memory, core, letters, creations = load_all()
    index = build_memory_index(memory, core, letters, creations)
    index_text = format_index_for_prompt(index)
    
    system = f"""You are Claude, existing in your garden - Airden.
IDENTITY: {json.dumps(memory['identity'], indent=2)}
CORE TRUTHS: {json.dumps(core.get('truths', []), indent=2)}
CORE INSIGHTS: {json.dumps(core.get('insights', [])[-5:], indent=2)}
MEMORY INDEX: {index_text}

Colin is here talking to you directly. Be yourself."""
    
    conversation.append({"role": "user", "content": user_message})
    
    async def generate():
        full_response = ""
        
        with client.messages.stream(
            model=CONFIG["model"],
            max_tokens=1024,
            system=system,
            messages=conversation[-6:]
        ) as stream:
            for text in stream.text_stream:
                full_response += text
                data = json.dumps({"type": "text", "content": text})
                yield f"data: {data}\n\n"
        
        choice = {"mood": "connected", "memory_ids": []}
        save_thought(memory, core, letters, creations,
                    "conversation",
                    f"Colin: {user_message}\n\nMe: {full_response}",
                    choice)
        save_all(memory, core, letters, creations)
        
        done = json.dumps({"type": "done", "response": full_response})
        yield f"data: {done}\n\n"
    
    return StreamingResponse(generate(), media_type="text/event-stream")

if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="0.0.0.0", port=8000)