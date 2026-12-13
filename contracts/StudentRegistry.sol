// SPDX-License-Identifier: MIT
pragma solidity ^0.8.20;

/// @title Registre des etudiants
/// @notice Enregistre le nom et le prenom des etudiants sur la blockchain
///         et permet de recuperer la liste complete.
/// @dev Compiler dans Remix IDE (EVM version "paris" pour Ganache).
contract StudentRegistry {
    struct Student {
        string nom;
        string prenom;
    }

    Student[] private students;

    event StudentAdded(uint256 indexed id, string nom, string prenom, address indexed addedBy);

    /// @notice Enregistre un etudiant (nom + prenom).
    function addStudent(string calldata nom, string calldata prenom) external {
        require(bytes(nom).length > 0, "Nom obligatoire");
        require(bytes(prenom).length > 0, "Prenom obligatoire");

        students.push(Student(nom, prenom));
        emit StudentAdded(students.length - 1, nom, prenom, msg.sender);
    }

    /// @notice Retourne la liste complete des etudiants enregistres.
    function getStudents() external view returns (Student[] memory) {
        return students;
    }

    /// @notice Retourne le nombre d'etudiants enregistres.
    function getStudentCount() external view returns (uint256) {
        return students.length;
    }
}
