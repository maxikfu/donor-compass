from dataclasses import dataclass
from typing import Annotated

from mcp.server.apps import Apps
from mcp.server.mcpserver import MCPServer
from mcp.server.transport_security import TransportSecuritySettings
from mcp.types import ToolAnnotations
from pydantic import Field

from donor_compass import service, widget
from donor_compass.workspace import Workspace

READ_ONLY = ToolAnnotations(read_only_hint=True, open_world_hint=False)

INSTRUCTIONS = (
    "Donor Compass ranks the food bank's major donors for outreach: an ask list "
    "(no gift yet this fiscal year) and a thank-you list (already gave), each donor "
    "with one channel (CALL, NOTE or EMAIL) and the staff owner from Raiser's Edge. "
    "It works on donor IDs, never names: staff look names up in Raiser's Edge. "
    "Prefer show_call_list when the user wants to see who to contact. Data is "
    "loaded outside this chat by staff; never ask the user to paste or attach "
    "export files."
)


@dataclass(frozen=True)
class Tools:
    workspace: Workspace

    def show_call_list(
        self,
        limit: Annotated[
            int,
            Field(
                description="How many donors to show per list, 1 to 100.", ge=1, le=100
            ),
        ] = 25,
    ) -> str:
        return service.to_json(service.call_list_payload(self.workspace, limit))

    def list_donors_to_contact(
        self,
        limit: Annotated[
            int,
            Field(
                description="How many donors to return per list, 1 to 100.",
                ge=1,
                le=100,
            ),
        ] = 25,
    ) -> str:
        return service.to_json(service.call_list_payload(self.workspace, limit))

    def get_donor(
        self,
        constituent_id: Annotated[
            str,
            Field(
                description="The donor's Raiser's Edge constituent ID, e.g. C106401."
            ),
        ],
    ) -> str:
        return service.to_json(service.donor_payload(self.workspace, constituent_id))


def build(workspace: Workspace) -> MCPServer[None]:
    tools = Tools(workspace)
    apps = Apps()
    page = widget.call_list_html()
    call_list_ui = widget.versioned_uri(page)
    apps.add_html_resource(
        call_list_ui,
        page,
        name="Donor call list",
        description="Interactive ranked call list with reasons and donor history.",
    )
    apps.tool(
        resource_uri=call_list_ui,
        name="show_call_list",
        title="Show call list",
        description=(
            "Opens the interactive outreach list: the ask list and the thank-you "
            "list, ranked, each donor with a channel (CALL, NOTE or EMAIL), its "
            "owner and why, plus each donor's gift and contact history on click."
        ),
        annotations=READ_ONLY,
    )(tools.show_call_list)
    server: MCPServer[None] = MCPServer(
        "donor-compass", instructions=INSTRUCTIONS, extensions=[apps]
    )
    server.add_tool(
        tools.list_donors_to_contact,
        name="list_donors_to_contact",
        description=(
            "The ask list and thank-you list as JSON, by constituent ID: rank, "
            "channel, owner, message type, reason, and the priority calculation."
        ),
        annotations=READ_ONLY,
    )
    server.add_tool(
        tools.get_donor,
        name="get_donor",
        description=(
            "Giving summary, recent gifts and recent staff contacts for one donor ID."
        ),
        annotations=READ_ONLY,
    )
    return server


@dataclass(frozen=True)
class HttpSettings:
    host: str
    port: int
    public_host: str | None


def http_settings(environment: dict[str, str]) -> HttpSettings:
    return HttpSettings(
        host=environment.get("DONOR_COMPASS_HOST", "127.0.0.1"),
        port=int(environment.get("DONOR_COMPASS_PORT", "8766")),
        public_host=environment.get("DONOR_COMPASS_PUBLIC_HOST") or None,
    )


def http_security(settings: HttpSettings) -> TransportSecuritySettings:
    hosts = [f"127.0.0.1:{settings.port}", f"localhost:{settings.port}"]
    if settings.public_host is not None:
        hosts.append(settings.public_host)
    return TransportSecuritySettings(allowed_hosts=hosts)


def serve_http(built: MCPServer[None], settings: HttpSettings) -> None:
    built.run(
        transport="streamable-http",
        host=settings.host,
        port=settings.port,
        stateless_http=True,
        transport_security=http_security(settings),
    )
