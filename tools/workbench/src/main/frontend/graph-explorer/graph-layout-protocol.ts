/*******************************************************************************
 * Copyright (c) 2026 Eclipse RDF4J contributors.
 *
 * All rights reserved. This program and the accompanying materials
 * are made available under the terms of the Eclipse Distribution License v1.0
 * which accompanies this distribution, and is available at
 * http://www.eclipse.org/org/documents/edl-v10.php.
 *
 * SPDX-License-Identifier: BSD-3-Clause
 *******************************************************************************/
import type { Graph } from "./graph-types.ts";
import type { computeGraphLayout, LayoutOptions } from "./graph-layout-engine.ts";

export type GraphLayoutResult = Awaited<ReturnType<typeof computeGraphLayout>>;
export type ExpansionStep = {kind: 'place'; anchorIds: readonly string[]} | {kind: 'route'; totalEdges: number; flow?: boolean} |
  /** Routes for a drawing as it stands (see routeDrawing); `moved` are the cards moved since it was last routed. */
  {kind: 'reroute'; moved?: readonly string[]};
export type GraphLayoutRequest = { requestId: number; graph: Graph; options: LayoutOptions; expansion?: ExpansionStep };
export type GraphLayoutReply =
  | { requestId: number; result: GraphLayoutResult }
  | { requestId: number; error: string };
