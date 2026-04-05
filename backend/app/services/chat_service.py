"""Chat service for trip-related conversations"""

import json
from typing import List, Optional, Dict, Any
from datetime import datetime

import httpx
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, desc

from backend.app.models.trip_models import (
    TripSession,
    TripChatMessage,
    TripPlan,
    MessageRole,
)
from backend.app.core.config import get_settings


class ChatService:
    """Service for managing trip chat conversations"""

    def __init__(self, db: AsyncSession):
        self.db = db
        self.settings = get_settings()

    async def send_message(
        self,
        session_id: str,
        message: str,
        history_limit: int = 10,
    ) -> Dict[str, Any]:
        """Send a message and get AI response"""

        # Get session with plan
        result = await self.db.execute(
            select(TripSession).where(TripSession.id == session_id).outerjoin(TripPlan)
        )
        session = result.scalar_one_or_none()

        if not session:
            return {
                "success": False,
                "reply": "会话不存在，请重新创建行程规划。",
            }

        # Get recent chat history
        history_result = await self.db.execute(
            select(TripChatMessage)
            .where(TripChatMessage.session_id == session_id)
            .order_by(desc(TripChatMessage.created_at))
            .limit(history_limit)
        )
        history = list(reversed(history_result.scalars().all()))

        # Build trip plan context
        trip_plan_dict = self._build_plan_context(session)

        # Save user message
        user_message = TripChatMessage(
            session_id=session_id,
            role=MessageRole.USER,
            content=message,
        )
        self.db.add(user_message)
        await self.db.commit()

        # Get AI response
        try:
            reply = await self._call_llm(message, trip_plan_dict, history)

            # Save assistant message
            assistant_message = TripChatMessage(
                session_id=session_id,
                role=MessageRole.ASSISTANT,
                content=reply,
            )
            self.db.add(assistant_message)
            await self.db.commit()

            return {
                "success": True,
                "reply": reply,
            }

        except Exception as e:
            return {
                "success": False,
                "reply": f"抱歉，AI服务暂时出现问题: {str(e)}",
            }

    async def get_chat_history(
        self,
        session_id: str,
        limit: int = 50,
        offset: int = 0,
    ) -> List[TripChatMessage]:
        """Get chat history for a session"""
        result = await self.db.execute(
            select(TripChatMessage)
            .where(TripChatMessage.session_id == session_id)
            .order_by(desc(TripChatMessage.created_at))
            .limit(limit)
            .offset(offset)
        )
        return list(result.scalars().all())

    async def clear_chat_history(self, session_id: str) -> bool:
        """Clear chat history for a session"""
        from sqlalchemy import delete

        await self.db.execute(
            delete(TripChatMessage).where(TripChatMessage.session_id == session_id)
        )
        await self.db.commit()

        return True

    def _build_plan_context(self, session: TripSession) -> Dict[str, Any]:
        """Build trip plan context for LLM"""
        if not session.plan:
            return {"status": "no_plan", "message": "暂无行程计划"}

        plan = session.plan
        return {
            "city": plan.city,
            "start_date": plan.start_date,
            "end_date": plan.end_date,
            "days": plan.days_data,
            "weather_info": plan.weather_info,
            "overall_suggestions": plan.overall_suggestions,
            "budget": plan.budget,
        }

    async def _call_llm(
        self,
        message: str,
        trip_plan_dict: Dict[str, Any],
        history: List[TripChatMessage],
    ) -> str:
        """Call LLM API for chat response"""

        # Build messages
        messages = [
            {"role": "system", "content": self._get_system_prompt()},
            {"role": "user", "content": self._build_context_message(trip_plan_dict)},
        ]

        # Add history
        for msg in history:
            messages.append(
                {
                    "role": msg.role.value,
                    "content": msg.content,
                }
            )

        # Add current message
        messages.append({"role": "user", "content": message})

        # Call LLM
        url = f"{self.settings.llm_base_url}/chat/completions"
        headers = {
            "Content-Type": "application/json",
            "Authorization": f"Bearer {self.settings.llm_api_key}",
        }
        payload = {
            "model": self.settings.llm_model_id,
            "messages": messages,
            "temperature": 0.7,
            "max_tokens": 1024,
        }

        async with httpx.AsyncClient(timeout=self.settings.llm_timeout) as client:
            response = await client.post(url, json=payload, headers=headers)
            response.raise_for_status()
            data = response.json()

            return data["choices"][0]["message"]["content"].strip()

    def _get_system_prompt(self) -> str:
        """Get system prompt for chat"""
        return """你是专业且贴心的私人旅行管家「旅途星辰AI」。

你当前正在为用户提供关于一份 **已生成的旅行计划** 的答疑服务。
用户可能会问你关于行程中的景点、酒店、餐饮、天气、交通、门票、费用等任何细节问题。

请根据下方提供的【当前旅行计划】JSON 上下文来回答用户的问题。
回答规则：
1. 如果行程数据中包含相关信息，请精确引用并给出详细回答。
2. 如果行程数据中没有明确信息，可以基于常识进行合理推断，但需说明"行程中未提供该信息，以下是建议"。
3. 回答要有温度、条理清晰，适当使用 emoji 增加亲切感 🌟。
4. 回答尽量简洁，控制在200字以内，除非用户要求详细展开。
5. 使用中文回答。"""

    def _build_context_message(self, trip_plan_dict: Dict[str, Any]) -> str:
        """Build context message with trip plan"""
        return f"【当前旅行计划】\n```json\n{json.dumps(trip_plan_dict, ensure_ascii=False, indent=2)}\n```"

    def message_to_dict(self, message: TripChatMessage) -> Dict[str, Any]:
        """Convert message to dictionary"""
        return {
            "id": message.id,
            "role": message.role.value,
            "content": message.content,
            "created_at": message.created_at.isoformat()
            if message.created_at
            else None,
            "metadata": message.message_metadata,
        }


# Legacy compatibility - direct function for simple use cases
async def chat_with_trip_context(
    message: str,
    trip_plan_dict: Dict[str, Any],
    history: Optional[List[Dict[str, str]]] = None,
) -> str:
    """Simple chat function (legacy compatibility)"""
    settings = get_settings()

    # Build messages
    messages = [
        {
            "role": "system",
            "content": """你是专业且贴心的私人旅行管家「旅途星辰AI」。
请根据提供的旅行计划上下文回答用户问题。""",
        },
        {
            "role": "user",
            "content": f"【当前旅行计划】\n```json\n{json.dumps(trip_plan_dict, ensure_ascii=False, indent=2)}\n```",
        },
    ]

    if history:
        for item in history:
            messages.append(
                {
                    "role": item.get("role", "user"),
                    "content": item.get("content", ""),
                }
            )

    messages.append({"role": "user", "content": message})

    # Call LLM
    url = f"{settings.llm_base_url}/chat/completions"
    headers = {
        "Content-Type": "application/json",
        "Authorization": f"Bearer {settings.llm_api_key}",
    }
    payload = {
        "model": settings.llm_model_id,
        "messages": messages,
        "temperature": 0.7,
        "max_tokens": 1024,
    }

    async with httpx.AsyncClient(timeout=settings.llm_timeout) as client:
        response = await client.post(url, json=payload, headers=headers)
        response.raise_for_status()
        data = response.json()

        return data["choices"][0]["message"]["content"].strip()
