"""gaitkit: two-phone treadmill gait analysis on top of Pose2Sim.

Pose estimation, calibration, triangulation and OpenSim inverse kinematics are done by Pose2Sim
(Univ. Grenoble Alpes, BSD-3). gaitkit adds treadmill gait metrics, right-vs-left and reference
comparison, flagged overlay videos with a reference "ghost", ranked focus areas and an HTML report.

Everything gaitkit produces is a hypothesis from video, not a diagnosis.
"""
__version__ = "0.2.0"
