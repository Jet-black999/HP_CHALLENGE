from app.schemas.chat import ChatIntent


def render(intent: ChatIntent, evidence, *, technical_enabled: bool = False) -> tuple[str, str]:
    en = intent.language == "en"
    if intent.operation == "unsupported":
        if technical_enabled:
            return (
                "I can query the simulated GPU inventory and cite technical sources. "
                "Reservations and commands are unsupported."
                if en
                else "Posso consultar o inventário simulado e citar fontes técnicas. "
                "Reservas e comandos não são suportados."
            ), "unsupported"
        answer = (
            "I can query the simulated GPU inventory. "
            "Reservations, commands and technical advice are not supported yet."
            if en
            else "Posso consultar o inventário simulado de GPUs. "
            "Reservas, comandos e recomendações técnicas ainda não são suportados."
        )
        return answer, "unsupported"
    if intent.operation == "clarify":
        answer = (
            "Please specify the GPU model, quantity or filter you want to query. "
            "Supported memory filters use an inclusive minimum in GB."
            if en
            else "Especifique o modelo, a quantidade ou o filtro que deseja consultar. "
            "O filtro de memória suportado é um mínimo inclusivo em GB."
        )
        return answer, "needs_clarification"
    data = evidence.data
    if evidence.status == "unknown_model":
        return (
            f"GPU model {data.model} was not found in the simulated inventory."
            if en
            else f"O modelo {data.model} não foi encontrado no inventário simulado."
        ), "no_data"
    if intent.reason == "future":
        dates = [
            (d.identifier, d.available_from.isoformat()) for d in data.devices if d.available_from
        ]
        if not dates:
            return (
                "No future availability estimate is recorded for the matching simulated devices."
                if en
                else "Não há previsão de disponibilidade futura registrada "
                "para os dispositivos simulados consultados."
            ), "no_data"
        return (
            ("Recorded estimates (not reservations): " if en else "Previsões registradas: ")
            + "; ".join(f"{identifier}: {date}" for identifier, date in dates)
        ), "answered"
    match evidence.tool_name:
        case "list_gpu_models":
            details = "; ".join(
                f"{m.model}: {m.total} GPUs, {m.memory_gb} GB "
                + ("per device" if en else "por unidade")
                for m in data.models
            )
            return (
                "Simulated inventory: " if en else "Inventário simulado: "
            ) + details + ".", "answered"
        case "get_inventory_summary":
            return (
                f"Simulated inventory: {data.total} GPUs; {data.available} available, "
                f"{data.in_use} in use and {data.maintenance} in maintenance."
                if en
                else f"Inventário simulado: {data.total} GPUs; {data.available} disponíveis, "
                f"{data.in_use} em uso e {data.maintenance} em manutenção."
            ), "answered"
        case "search_gpu_devices":
            states = {"AVAILABLE": "disponível", "IN_USE": "em uso", "MAINTENANCE": "em manutenção"}
            details = "; ".join(
                f"{d.identifier} ({d.model}, {d.memory_gb} GB, "
                + (d.status.value if en else states[d.status])
                + ")"
                for d in data.devices
            )
            prefix = (
                f"{data.count} matching simulated GPUs"
                if en
                else f"{data.count} GPUs no inventário simulado correspondem à consulta"
            )
            return prefix + (": " + details if details else "") + ".", "answered"
        case "check_availability":
            model = data.model or ("matching GPUs" if en else "GPUs que atendem aos filtros")
            if en:
                answer = ("Yes." if data.can_allocate else "No.") + (
                    f" {data.available} {model} available in the simulated inventory, "
                    f"out of {data.total} total; requested quantity: {data.quantity}."
                )
            else:
                answer = ("Sim." if data.can_allocate else "Não.") + (
                    f" Há {data.available} {model} disponíveis no inventário simulado, "
                    f"de {data.total} no total; quantidade solicitada: {data.quantity}."
                )
            return answer, "answered"
    raise ValueError("Unrenderable evidence")
