"""Hand-built osmnx-style graphs for tests (projected CRS, metres)."""
import networkx as nx
from shapely.geometry import LineString

from tests.geom_helpers import arc, build_path

CRS = "EPSG:32644"


def tiny_graph():
    """Arc edge stored both ways (tertiary), a straight edge without geometry, a residential arc."""
    G = nx.MultiDiGraph(crs=CRS)
    xy = arc(150, 90, 12)
    G.add_node(1, x=xy[0][0], y=xy[0][1])
    G.add_node(2, x=xy[-1][0], y=xy[-1][1])
    G.add_edge(1, 2, 0, osmid=111, highway="tertiary", geometry=LineString(xy))
    G.add_edge(2, 1, 0, osmid=111, highway="tertiary", geometry=LineString(xy[::-1]))

    G.add_node(3, x=xy[-1][0] + 300.0, y=xy[-1][1] + 300.0)
    G.add_edge(2, 3, 0, osmid=[222, 223], highway=["unclassified", "track"])

    res = build_path([("straight", 100.0, 2), ("arc", 80.0, -90.0, 10), ("straight", 100.0, 2)],
                     start=(5000.0, 5000.0))
    G.add_node(4, x=res[0][0], y=res[0][1])
    G.add_node(5, x=res[-1][0], y=res[-1][1])
    G.add_edge(4, 5, 0, osmid=333, highway="residential", geometry=LineString(res))
    return G
