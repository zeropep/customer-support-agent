import dotenv

dotenv.load_dotenv()
from openai import OpenAI
import asyncio
import streamlit as st
from agents import InputGuardrailTripwireTriggered, OutputGuardrailTripwireTriggered, Runner, SQLiteSession
from agents.voice import AudioInput, VoicePipeline
from models import UserAccountContext
from my_agents.triage_agent import triage_agent
import numpy as np
import wave, io
from workflow import CustomWorkflow
import sounddevice as sd

client = OpenAI()

user_account_ctx = UserAccountContext(
    customer_id=1,
    name="deockpal",
    tier="basic",
    email="test@test.com",
)


if "session" not in st.session_state:
    st.session_state["session"] = SQLiteSession(
        "chat-history",
        "customer-support-memory.db",
    )
session = st.session_state["session"]

if "agent" not in st.session_state:
    st.session_state["agent"] = triage_agent


# async def paint_history():
#     messages = await session.get_items()
#     for message in messages:
#         if "role" in message:
#             with st.chat_message(message["role"]):
#                 if message["role"] == "user":
#                     st.write(message["content"])
#                 else:
#                     if message["type"] == "message":
#                         st.write(message["content"][0]["text"].replace("$", "\\$"))


# asyncio.run(paint_history())

def convert_audio(audio_input):
    audio_data = audio_input.getvalue()
    
    with wave.open(io.BytesIO(audio_data), "rb") as wav_file:
        audio_frames = wav_file.readframes(-1)

    return np.frombuffer(audio_frames, dtype=np.int16)

async def run_agent(audio_input):

    with st.chat_message("ai"):
        # text_placeholder = st.empty()
        # response = ""

        # st.session_state["text_placeholder"] = text_placeholder
        status_container = st.status("⏳ Processing voice message...")

        try:

            # audio
            # turn audio into a numpy array
            # create custom workflow
            # create the pipeline

            audio_array = convert_audio(audio_input)
            audio = AudioInput(buffer=audio_array)

            workflow = CustomWorkflow(context=user_account_ctx)
            pipeline = VoicePipeline(workflow=workflow)

            status_container.update(label="Running workflow", state="running")

            result = await pipeline.run(audio)

            player = sd.OutputStream(
                samplerate=24000, 
                channels=1,
                dtype=np.int16,
            )
            player.start()

            status_container.update(state="complete")

            # async for event in stream.stream_events():
            #     if event.type == "raw_response_event":
            #         if event.data.type == "response.output_text.delta":
            #             response += event.data.delta
            #             text_placeholder.write(response.replace("$", "\\$"))

                # elif event.type == "agent_updated_stream_event":
                #     if st.session_state["agent"].name != event.new_agent.name:
                #         st.write(f"🥗 Transfered from {st.session_state["agent"].name} to {event.new_agent.name}")
                #         st.session_state["agent"] = event.new_agent
                #         text_placeholder = st.empty()
                #         response = ""

            async for event in result.stream():
                if event.type == "voice_stream_event_audio":
                    player.write(event.data)

        except InputGuardrailTripwireTriggered:
            st.write("I cant't help you with that.")

        except OutputGuardrailTripwireTriggered:
            st.write("Cant show you that answer.")
            # st.session_state["text_placeholder"].empty()


audio_input = st.audio_input(
    "Record your message",
)

if audio_input:

    # if "text_placeholder" in st.session_state:
    #     st.session_state["text_placeholder"].empty()

    # if audio_input:
    with st.chat_message("human"):
        st.audio(audio_input)
    asyncio.run(run_agent(audio_input))


with st.sidebar:
    reset = st.button("Reset memory")
    if reset:
        asyncio.run(session.clear_session())
    st.write(asyncio.run(session.get_items()))