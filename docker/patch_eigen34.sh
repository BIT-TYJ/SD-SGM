#!/bin/bash
# Applied to the copy of the sources inside the image only (upstream files are untouched).
# SemanticGraph::build_graph takes `double subinterval` and uses it in Eigen sizes / indices
# (`3 * subinterval`, `subinterval + int(...)`). Eigen 3.3.7 (authors' setup) converted it silently;
# Eigen 3.4 interprets a double index as an IndexedView and fails to compile. Make it an int.
set -e
f=semgraph/SemanticGraph.cpp
sed -i 's/SemanticGraph::build_graph(std::vector<SDSGM::Bbox> cluster_boxes, double edge_dis_th, double subinterval)/SemanticGraph::build_graph(std::vector<SDSGM::Bbox> cluster_boxes, double edge_dis_th, double subinterval_d)/' $f
sed -i '/SemanticGraph::build_graph(std::vector<SDSGM::Bbox> cluster_boxes, double edge_dis_th, double subinterval_d)/{n;s/$/\n        const int subinterval = int(subinterval_d);/}' $f
grep -n -A3 "double subinterval_d" $f
