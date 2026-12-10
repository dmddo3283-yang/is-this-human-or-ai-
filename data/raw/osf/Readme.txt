## README

This folder contains all files required to run the analyses presented in the Paper
"A Comparative Evaluation of Measures to Assess Randomness in Human-Generated Sequences"


- compare_randomness_measures.Rproj: This project file can be opened using RStudio. This
will set the working directory automatically to this folder so that all analyeses can 
be run. 
- publication_randomness_measures.Rmd: This R-Markdown file runs all analyses conducted in the paper.
To ensure replicability of the analyes, it is important to execute the analyses in the order 
specified in this script.
- compute_all_rand_measures.R: This script contains all functions required to compute 
the randomness measures investigated in this paper. This script is called by 
publication_randomness_measures.Rmd during the analysis. This script can also be used 
by anyone interested in computing these randomness measures for their own research. 

This folder also contains the analyzed data set (data.csv) including the documentation of all
its variables (codebook.txt) as well as the sequences of numbers generated through the 
R package 'random' based on atmospheric noise data (true_random_sequences.csv). 
