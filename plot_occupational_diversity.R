# Render portfolio figures from the saved training and evaluation outputs.
library(jsonlite)

args <- commandArgs(trailingOnly = TRUE)
model_dir <- if (length(args) >= 1) args[1] else "models/occupational_diversity/v1"
evaluation <- if (length(args) >= 2) args[2] else "occupational_diversity_evaluation.json"
destination <- if (length(args) >= 3) args[3] else "occupational_diversity_figures.pdf"
metadata <- fromJSON(file.path(model_dir, "metadata.json"))
results <- fromJSON(evaluation, simplifyVector = FALSE)
occupations <- read.csv(file.path(model_dir, "occupation_clusters.csv"))
colors <- c("#0072B2", "#D55E00", "#009E73", "#CC79A7")
axes_color <- "#465564"
ink <- "#152637"

pdf(destination, width = 11, height = 7, family = "Helvetica", useDingbats = FALSE)
par(mfrow = c(1, 2), mar = c(5, 5, 4, 1.5), oma = c(2, 1, 2, 1),
    col.axis = axes_color, col.lab = ink, col.main = ink, bty = "l")
pca <- metadata$pca
plot(seq_along(pca$explained_variance_ratios), cumsum(pca$explained_variance_ratios),
     type = "l", lwd = 2.5, col = colors[1], ylim = c(0, 1.02), yaxs = "i",
     xlab = "Principal components", ylab = "Cumulative explained variance",
     main = sprintf("PCA retains %.1f%% at %d components",
                    100 * sum(pca$explained_variance_ratios[seq_len(pca$selected_components)]),
                    pca$selected_components))
abline(h = pca$variance_target, col = axes_color, lty = 3)
abline(v = pca$selected_components, col = colors[1], lty = 3)
points(pca$sweep$components, pca$sweep$cumulative_variance, pch = 16, col = colors[1], cex = .7)
legend("bottomright", "85% selection threshold", lty = 3, col = axes_color, bty = "n", cex = .85)

sweep <- metadata$kmeans$sweep
plot(sweep$clusters, sweep$silhouette, type = "o", pch = 16, lwd = 2.5, col = colors[2],
     ylim = c(0, .25), xaxt = "n", xlab = "Number of clusters", ylab = "Silhouette score",
     main = sprintf("Selected K-Means model has %d clusters", metadata$kmeans$selected_clusters))
axis(1, at = sweep$clusters)
points(metadata$kmeans$selected$clusters, metadata$kmeans$selected$silhouette, pch = 1, cex = 2, lwd = 2)
mtext("Model selection on 910 occupations", side = 3, outer = TRUE, font = 2, col = ink, line = .5)
mtext("Scaled O*NET ratings  |  PCA and K-Means fitted without athlete profiles",
      side = 1, outer = TRUE, col = axes_color, line = 0)

par(mfrow = c(1, 1), mar = c(5, 5, 4, 2), oma = c(2, 1, 1, 1))
plot(occupations$PC1, occupations$PC2, col = adjustcolor(colors[occupations$Cluster.v1 + 1], alpha.f = .66),
     pch = 16, cex = .85, xlab = sprintf("PC1 (%.1f%% variance)", 100 * pca$explained_variance_ratios[1]),
     ylab = sprintf("PC2 (%.1f%% variance)", 100 * pca$explained_variance_ratios[2]),
     main = "Occupational clusters projected onto the first two components")
counts <- table(occupations$Cluster.v1)
legend("topright", sprintf("Cluster %s (n = %d)", names(counts), counts),
       col = colors, pch = 16, bty = "n", cex = .94)
mtext("Display uses 2 dimensions; cluster assignment uses all selected PCA components.",
      side = 1, outer = TRUE, col = axes_color, line = 0)

par(mfrow = c(1, 2), mar = c(6, 5, 4, 1.5), oma = c(2, 1, 2, 1))
methods <- c("embedding_control", "pca", "kmeans", "hybrid")
labels <- c("Embedding\ncontrol", "PCA", "K-Means", "Hybrid")
deltas <- lapply(methods, function(name) results$heldout[[name]]$comparison$deltas)

change_bars <- function(values, title, ylabel, threshold, color) {
    bounds <- range(c(0, values, threshold))
    padding <- max(diff(bounds) * .18, .01)
    at <- barplot(values, names.arg = labels, col = adjustcolor(color, alpha.f = .83),
                  border = NA, ylim = bounds + c(-padding, padding), ylab = ylabel, main = title)
    abline(h = 0, col = axes_color)
    abline(h = threshold, lty = 2, lwd = 1.4, col = axes_color)
    text(at, values, sprintf("%+.3f", values), pos = ifelse(values >= 0, 3, 1), cex = .8)
}

change_bars(vapply(deltas, function(x) x$cluster_coverage, numeric(1)),
            "Change in cluster coverage", "Mean distinct clusters per visible group",
            results$thresholds$min_cluster_gain, colors[1])
change_bars(vapply(deltas, function(x) x$mean_relevance, numeric(1)),
            "Change in existing relevance score", "Mean relevance per visible group",
            -results$thresholds$max_mean_relevance_loss, colors[2])
mtext("Held-out Stage 5 candidate lists compared with production", side = 3, outer = TRUE,
      font = 2, col = ink, line = .5)
mtext("Top three per group  |  Dashed lines show the predeclared evaluation thresholds",
      side = 1, outer = TRUE, col = axes_color, line = 0)
invisible(dev.off())
