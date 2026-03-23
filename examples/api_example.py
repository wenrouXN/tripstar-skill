#!/usr/bin/env python3
"""
TripStar Skill 示例：Python API 调用
"""

import asyncio
from tripstar_skill import TripStarSkill
from tripstar_skill.models.schemas import TripRequest


async def main():
    """主函数"""
    # 初始化 Skill
    skill = TripStarSkill()

    # 创建请求
    request = TripRequest(
        city="北京",
        start_date="2025-06-01",
        end_date="2025-06-03",
        travel_days=3,
        transportation="公共交通",
        accommodation="经济型酒店",
        preferences=["历史文化", "美食"],
        free_text_input="希望多安排一些博物馆",
    )

    print(f"🚀 开始规划 {request.city} 的 {request.travel_days} 天旅行...")

    # 调用规划
    trip_plan = await skill.plan_trip(request)

    # 打印结果
    print(f"\n✅ 旅行计划生成成功!")
    print(f"城市: {trip_plan.city}")
    print(f"日期: {trip_plan.start_date} 至 {trip_plan.end_date}")
    print(f"天数: {len(trip_plan.days)}")

    # 打印每日行程
    for day in trip_plan.days:
        print(f"\n📍 第{day.day_index + 1}天 ({day.date})")
        print(f"  描述: {day.description}")

        if day.hotel:
            print(f"  酒店: {day.hotel.name}")

        if day.attractions:
            print(f"  景点:")
            for attr in day.attractions:
                print(f"    - {attr.name} ({attr.category})")

        if day.meals:
            print(f"  餐饮:")
            for meal in day.meals:
                print(f"    - {meal.type}: {meal.name}")

    # 预算信息
    if trip_plan.budget:
        print(f"\n💰 预算:")
        print(f"  景点: ¥{trip_plan.budget.total_attractions}")
        print(f"  酒店: ¥{trip_plan.budget.total_hotels}")
        print(f"  餐饮: ¥{trip_plan.budget.total_meals}")
        print(f"  交通: ¥{trip_plan.budget.total_transportation}")
        print(f"  总计: ¥{trip_plan.budget.total}")


if __name__ == "__main__":
    asyncio.run(main())
